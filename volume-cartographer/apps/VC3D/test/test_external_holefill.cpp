#include "ExternalHoleFill.hpp"
#include "VCSettings.hpp"
#include "vc/core/util/QuadSurface.hpp"

#include <QProcess>
#include <QSettings>
#include <QTemporaryDir>
#include <QtTest/QtTest>

#include <opencv2/core.hpp>

#include <filesystem>
#include <stdexcept>

namespace {
// A 5x5 grid with two missing cells: (row 2, col 2) and (row 1, col 3).
cv::Mat_<cv::Vec3f> gridWithHoles()
{
    cv::Mat_<cv::Vec3f> points(5, 5);
    for (int r = 0; r < 5; ++r)
        for (int c = 0; c < 5; ++c) points(r, c) = {20.f * c, 20.f * r, 7.f};
    points(2, 2) = {-1, -1, -1};
    points(1, 3) = {-1, -1, -1};
    return points;
}

// What the external tool writes: the input grid with its holes filled and the codes.
void writeToolOutput(const std::filesystem::path& in, const std::filesystem::path& out, uint8_t centreCode)
{
    auto filled = load_quad_from_tifxyz(in, SURF_LOAD_IGNORE_MASK);
    (*filled->rawPointsPtr())(2, 2) = {40, 40, 9};
    (*filled->rawPointsPtr())(1, 3) = {60, 20, 8};
    cv::Mat_<uint8_t> codes(5, 5, uint8_t(0));
    codes(2, 2) = centreCode;
    codes(1, 3) = vc3d::holefill::FLAGGED;
    filled->setChannel(vc3d::holefill::CHANNEL, codes);
    filled->saveAsNew(out, true);
}
} // namespace

class ExternalHoleFillTest : public QObject
{
    Q_OBJECT

private slots:
    void offUnlessACommandIsSet()
    {
        QTemporaryDir configDir;
        QVERIFY(configDir.isValid());
        qputenv("VC3D_CONFIG_DIR", configDir.path().toUtf8());
        QVERIFY(vc3d::holefill::configuredCommand().isEmpty());
        {
            QSettings settings(vc3d::settingsFilePath(), QSettings::IniFormat);
            settings.setValue(vc3d::settings::tools::EXTERNAL_HOLEFILL_COMMAND, QStringLiteral("  "));
        }
        QVERIFY(vc3d::holefill::configuredCommand().isEmpty());
        {
            QSettings settings(vc3d::settingsFilePath(), QSettings::IniFormat);
            settings.setValue(vc3d::settings::tools::EXTERNAL_HOLEFILL_COMMAND, QStringLiteral("python3 -m vc_holefill"));
        }
        const auto command = vc3d::holefill::configuredCommand();
        QCOMPARE(command, QStringList({"python3", "-m", "vc_holefill"}));
        QCOMPARE(vc3d::holefill::arguments(command, "in", "out", "--scroll PHerc0139 --workers 2"),
                 QStringList({"-m", "vc_holefill", "fill", "in", "out", "--scroll", "PHerc0139", "--workers", "2"}));
    }

    void appliesFillsToMissingCellsOnly()
    {
        QTemporaryDir dir;
        QVERIFY(dir.isValid());
        const std::filesystem::path root = dir.path().toStdString();
        QuadSurface surface(gridWithHoles(), {0.05f, 0.05f});
        // A mask at twice the grid resolution, cleared at the holes.
        cv::Mat_<uint8_t> mask(10, 10, uint8_t(255));
        mask(cv::Rect(4, 4, 2, 2)).setTo(0);
        mask(cv::Rect(6, 2, 2, 2)).setTo(0);
        surface.setChannel("mask", mask);
        // (row 1, col 3) is hidden by the user: it keeps its retained coordinates.
        surface.maskedVertices.set({3, 1}, {60, 20, 7});

        vc3d::holefill::writeInput(surface, root / "in.tifxyz");
        auto written = load_quad_from_tifxyz(root / "in.tifxyz");
        QCOMPARE((*written->rawPointsPtr())(2, 2), cv::Vec3f(-1, -1, -1));
        QCOMPARE((*written->rawPointsPtr())(0, 1), cv::Vec3f(20, 0, 7));

        writeToolOutput(root / "in.tifxyz", root / "out.tifxyz", vc3d::holefill::FILLED);
        const cv::Mat_<cv::Vec3f> before = surface.rawPointsPtr()->clone();
        const auto applied = vc3d::holefill::applyOutput(surface, root / "out.tifxyz");
        QCOMPARE(applied.filled, 1);
        QCOMPARE(applied.flagged, 0);
        const auto& after = *surface.rawPointsPtr();
        QCOMPARE(after(2, 2), cv::Vec3f(40, 40, 9));
        QCOMPARE(after(1, 3), cv::Vec3f(-1, -1, -1));
        for (int r = 0; r < 5; ++r)
            for (int c = 0; c < 5; ++c)
                if (!(r == 2 && c == 2)) QCOMPARE(after(r, c), before(r, c));
        const cv::Mat codes = surface.channel(vc3d::holefill::CHANNEL, SURF_CHANNEL_NORESIZE);
        QCOMPARE(codes.at<uint8_t>(2, 2), uint8_t(vc3d::holefill::FILLED));
        QCOMPARE(codes.at<uint8_t>(1, 3), uint8_t(0));
        const cv::Mat newMask = surface.channel("mask", SURF_CHANNEL_NORESIZE);
        QCOMPARE(cv::countNonZero(newMask(cv::Rect(4, 4, 2, 2))), 4);
        QCOMPARE(cv::countNonZero(newMask(cv::Rect(6, 2, 2, 2))), 0);
    }

    void countsFlaggedFills()
    {
        QTemporaryDir dir;
        QVERIFY(dir.isValid());
        const std::filesystem::path root = dir.path().toStdString();
        QuadSurface surface(gridWithHoles(), {0.05f, 0.05f});
        vc3d::holefill::writeInput(surface, root / "in.tifxyz");
        writeToolOutput(root / "in.tifxyz", root / "out.tifxyz", vc3d::holefill::FILLED);
        const auto applied = vc3d::holefill::applyOutput(surface, root / "out.tifxyz");
        QCOMPARE(applied.filled, 2);
        QCOMPARE(applied.flagged, 1);
        QCOMPARE((*surface.rawPointsPtr())(1, 3), cv::Vec3f(60, 20, 8));
    }

    void rejectsOutputForAnotherGrid()
    {
        QTemporaryDir dir;
        QVERIFY(dir.isValid());
        const std::filesystem::path root = dir.path().toStdString();
        QuadSurface surface(gridWithHoles(), {0.05f, 0.05f});
        vc3d::holefill::writeInput(surface, root / "in.tifxyz");
        // No holefill channel.
        QuadSurface(gridWithHoles(), {0.05f, 0.05f}).saveAsNew(root / "plain.tifxyz", true);
        QVERIFY_THROWS_EXCEPTION(std::runtime_error, vc3d::holefill::applyOutput(surface, root / "plain.tifxyz"));
        writeToolOutput(root / "in.tifxyz", root / "out.tifxyz", vc3d::holefill::FILLED);
        QuadSurface smaller(cv::Mat_<cv::Vec3f>(4, 5, cv::Vec3f(1, 1, 1)), {0.05f, 0.05f});
        QVERIFY_THROWS_EXCEPTION(std::runtime_error, vc3d::holefill::applyOutput(smaller, root / "out.tifxyz"));
    }

    // With the real tool: VC_HOLEFILL_E2E_COMMAND (e.g. vc-holefill), VC_HOLEFILL_E2E_MESH (a tifxyz
    // with holes, in the voxels of the volume VC_HOLEFILL_E2E_ARGS names) and optionally
    // VC_HOLEFILL_E2E_SAVE (where to write the result).
    void runsTheConfiguredCommandOnARealMesh()
    {
        const auto command = QProcess::splitCommand(qEnvironmentVariable("VC_HOLEFILL_E2E_COMMAND"));
        const auto mesh = qEnvironmentVariable("VC_HOLEFILL_E2E_MESH");
        if (command.isEmpty() || mesh.isEmpty()) QSKIP("VC_HOLEFILL_E2E_COMMAND and VC_HOLEFILL_E2E_MESH are not set");
        QTemporaryDir dir;
        QVERIFY(dir.isValid());
        auto surface = load_quad_from_tifxyz(mesh.toStdString());
        const cv::Mat_<cv::Vec3f> before = surface->rawPointsPtr()->clone();
        const QString in = dir.filePath("in.tifxyz"), out = dir.filePath("out.tifxyz");
        vc3d::holefill::writeInput(*surface, in.toStdString());
        QProcess tool;
        tool.setProcessChannelMode(QProcess::ForwardedChannels);
        tool.start(command.front(),
                   vc3d::holefill::arguments(command, in, out, qEnvironmentVariable("VC_HOLEFILL_E2E_ARGS")));
        QVERIFY(tool.waitForFinished(-1));
        QCOMPARE(tool.exitCode(), 0);
        const auto applied = vc3d::holefill::applyOutput(*surface, out.toStdString());
        QVERIFY(applied.filled > 0);
        const auto& after = *surface->rawPointsPtr();
        const cv::Mat codes = surface->channel(vc3d::holefill::CHANNEL, SURF_CHANNEL_NORESIZE);
        int changed = 0, flagged = 0;
        for (int r = 0; r < after.rows; ++r) {
            for (int c = 0; c < after.cols; ++c) {
                const bool wasValid = vc::geometry::validSurfacePoint(before(r, c));
                if (wasValid) QCOMPARE(after(r, c), before(r, c));
                if (!wasValid && vc::geometry::validSurfacePoint(after(r, c))) ++changed;
                flagged += codes.at<uint8_t>(r, c) == vc3d::holefill::FLAGGED;
            }
        }
        QCOMPARE(changed, applied.filled);
        QCOMPARE(flagged, applied.flagged);
        qInfo("filled %d cells, %d QA-flagged", applied.filled, applied.flagged);
        if (const auto save = qEnvironmentVariable("VC_HOLEFILL_E2E_SAVE"); !save.isEmpty())
            surface->saveAsNew(save.toStdString(), true);
    }
};

QTEST_GUILESS_MAIN(ExternalHoleFillTest)
#include "test_external_holefill.moc"
