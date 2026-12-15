#include "ExternalHoleFill.hpp"

#include "VCSettings.hpp"
#include "vc/core/util/QuadSurface.hpp"

#include <QProcess>
#include <QSettings>

#include <stdexcept>

namespace vc3d::holefill {

QStringList configuredCommand()
{
    const QSettings settings(vc3d::settingsFilePath(), QSettings::IniFormat);
    return QProcess::splitCommand(settings.value(vc3d::settings::tools::EXTERNAL_HOLEFILL_COMMAND).toString().trimmed());
}

QStringList arguments(const QStringList& command, const QString& in, const QString& out, const QString& extra)
{
    return command.mid(1) + QStringList{QStringLiteral("fill"), in, out} + QProcess::splitCommand(extra);
}

void writeInput(QuadSurface& surface, const std::filesystem::path& in)
{
    const cv::Mat_<cv::Vec3f>* points = surface.rawPointsPtr();
    if (!points || points->empty()) throw std::runtime_error("the surface has no coordinate grid");
    QuadSurface copy(points->clone(), surface.scale());
    copy.saveAsNew(in, true);
}

Applied applyOutput(QuadSurface& surface, const std::filesystem::path& out)
{
    const auto result = load_quad_from_tifxyz(out, SURF_LOAD_IGNORE_MASK);
    cv::Mat_<cv::Vec3f>* points = surface.rawPointsPtr();
    const cv::Mat_<cv::Vec3f>* filled = result ? result->rawPointsPtr() : nullptr;
    const cv::Mat codes = result ? result->channel(CHANNEL, SURF_CHANNEL_NORESIZE) : cv::Mat();
    if (!points || !filled || filled->size() != points->size() || codes.type() != CV_8UC1 ||
        codes.size() != points->size()) {
        throw std::runtime_error("the tool's output has no holefill channel or does not match the surface grid");
    }
    cv::Mat mask = surface.channel("mask", SURF_CHANNEL_NORESIZE).clone();
    const bool scaledMask = !mask.empty() && mask.type() == CV_8UC1 && mask.cols % points->cols == 0 &&
                            mask.rows % points->rows == 0;
    const int maskX = scaledMask ? mask.cols / points->cols : 0;
    const int maskY = scaledMask ? mask.rows / points->rows : 0;

    Applied applied;
    cv::Mat_<uint8_t> kept(points->size(), uint8_t(UNTOUCHED));
    for (int r = 0; r < points->rows; ++r) {
        for (int c = 0; c < points->cols; ++c) {
            const auto code = codes.at<uint8_t>(r, c);
            if (code == UNTOUCHED || vc::geometry::validSurfacePoint((*points)(r, c)) ||
                surface.maskedVertices.get({c, r})) {
                continue;
            }
            if (code == FILLED || code == FLAGGED) {
                if (!vc::geometry::validSurfacePoint((*filled)(r, c))) continue;
                (*points)(r, c) = (*filled)(r, c);
                ++applied.filled;
                applied.flagged += code == FLAGGED;
                if (scaledMask) mask(cv::Rect(c * maskX, r * maskY, maskX, maskY)).setTo(255);
            }
            kept(r, c) = code;
        }
    }
    surface.setChannel(CHANNEL, kept);
    if (scaledMask) surface.setChannel("mask", mask);
    surface.invalidateCache();
    return applied;
}

} // namespace vc3d::holefill
