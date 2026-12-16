// Coverage for the free `load_quad_from_tifxyz` factory in QuadSurface.cpp.

#define DOCTEST_CONFIG_IMPLEMENT_WITH_MAIN
#include <doctest/doctest.h>

#include "vc/core/util/QuadSurface.hpp"

#include <vc_reader/image_write.hpp>

#include <filesystem>
#include <fstream>
#include <opencv2/core.hpp>
#include <random>
#include <stdexcept>
#include <string>
#include <vector>

namespace fs = std::filesystem;

namespace {

#ifndef VC_TEST_FIXTURES_DIR
#define VC_TEST_FIXTURES_DIR "core/test/data"
#endif

fs::path fixtureSegment(const std::string& name)
{
    return fs::path(VC_TEST_FIXTURES_DIR) / "segments" / name;
}

} // namespace

TEST_CASE("load_quad_from_tifxyz: returns a valid surface for a real fixture")
{
    auto seg = fixtureSegment("20241113070770");
    REQUIRE(fs::exists(seg / "meta.json"));
    auto qs = load_quad_from_tifxyz(seg.string(), 0);
    REQUIRE(qs);
    qs->ensureLoaded();
    CHECK(qs->rawPointsPtr() != nullptr);
    CHECK(qs->rawPointsPtr()->rows == 129);
    CHECK(qs->rawPointsPtr()->cols == 129);
    CHECK(qs->meta["uuid"].get<std::string>() == "20241113070770");
}

TEST_CASE("load_quad_from_tifxyz: a negative coordinate marks the vertex invalid")
{
    const auto dir = fs::temp_directory_path() / ("vc_negative_vertex_" + std::to_string(std::random_device{}()));
    fs::create_directories(dir);
    const float x[] = {1, -2.5f, 3, 4}, y[] = {1, 2, -0.5f, 4}, z[] = {1, 2, 3, 4};
    vcr::sources::writeTiff(dir / "x.tif", x, "<f4", 2, 2);
    vcr::sources::writeTiff(dir / "y.tif", y, "<f4", 2, 2);
    vcr::sources::writeTiff(dir / "z.tif", z, "<f4", 2, 2);
    std::ofstream(dir / "meta.json") << R"({"scale": [1.0, 1.0], "uuid": "negative"})";
    const auto qs = load_quad_from_tifxyz(dir);
    const auto& points = *qs->rawPointsPtr();
    CHECK(points(0, 0) == cv::Vec3f(1, 1, 1));
    CHECK(points(0, 1) == cv::Vec3f(-1, -1, -1));
    CHECK(points(1, 0) == cv::Vec3f(-1, -1, -1));
    CHECK(points(1, 1) == cv::Vec3f(4, 4, 4));
    fs::remove_all(dir);
}

TEST_CASE("load_quad_from_tifxyz: partial mask values hide a vertex and keep its coordinates for saving (#2482)")
{
    // One mask rule for loading and for vertexMask(): only 255 keeps a vertex, at
    // grid size and oversampled alike. A partly opaque pixel (1/128/254) hides the
    // vertex, and its stored XYZ must survive pointsForStorage() (i.e. a save).
    const auto dir = fs::temp_directory_path() / ("vc_partial_mask_" + std::to_string(std::random_device{}()));
    fs::create_directories(dir);
    const float x[] = {1, 2, 3, 4}, y[] = {5, 6, 7, 8}, z[] = {9, 10, 11, 12};
    vcr::sources::writeTiff(dir / "x.tif", x, "<f4", 2, 2);
    vcr::sources::writeTiff(dir / "y.tif", y, "<f4", 2, 2);
    vcr::sources::writeTiff(dir / "z.tif", z, "<f4", 2, 2);
    std::ofstream(dir / "meta.json") << R"({"scale": [1.0, 1.0], "uuid": "partial"})";
    for (const int factor : {1, 2}) {
        CAPTURE(factor);
        const uint8_t values[] = {255, 128, 254, 1};
        std::vector<uint8_t> mask(std::size_t(4 * factor * factor), 255);
        for (int r = 0; r < 2 * factor; ++r)
            for (int c = 0; c < 2 * factor; ++c)
                if (r % factor == factor - 1 && c % factor == factor - 1)
                    mask[std::size_t(r * 2 * factor + c)] = values[(r / factor) * 2 + c / factor];
        vcr::sources::writeTiff(dir / "mask.tif", mask.data(), "|u1", 2 * factor, 2 * factor);

        const auto qs = load_quad_from_tifxyz(dir);
        const auto& points = *qs->rawPointsPtr();
        const auto valid = qs->vertexMask();
        REQUIRE(valid.size() == cv::Size(2, 2));
        CHECK(int(valid(0, 0)) == 255);
        CHECK(points(0, 0) == cv::Vec3f(1, 5, 9));
        for (const cv::Point cell : {cv::Point(1, 0), cv::Point(0, 1), cv::Point(1, 1)}) {
            CHECK(int(valid(cell)) == 0);
            CHECK(points(cell) == cv::Vec3f(-1, -1, -1));
        }
        const auto stored = qs->pointsForStorage();
        CHECK(stored(0, 1) == cv::Vec3f(2, 6, 10));
        CHECK(stored(1, 0) == cv::Vec3f(3, 7, 11));
        CHECK(stored(1, 1) == cv::Vec3f(4, 8, 12));
    }
    fs::remove_all(dir);
}

TEST_CASE("load_quad_from_tifxyz: float masks just below 255 hide the vertex in vertexMask too (#2482)")
{
    // Rounding a float mask to 8 bits must not lift 254.6 to 255: the loader and
    // vertexMask() apply the same >= 255 rule to the typed values.
    const auto dir = fs::temp_directory_path() / ("vc_float_mask_" + std::to_string(std::random_device{}()));
    fs::create_directories(dir);
    const float x[] = {1, 2, 3, 4, 5, 6}, y[] = {1, 2, 3, 4, 5, 6}, z[] = {1, 2, 3, 4, 5, 6};
    vcr::sources::writeTiff(dir / "x.tif", x, "<f4", 1, 6);
    vcr::sources::writeTiff(dir / "y.tif", y, "<f4", 1, 6);
    vcr::sources::writeTiff(dir / "z.tif", z, "<f4", 1, 6);
    std::ofstream(dir / "meta.json") << R"({"scale": [1.0, 1.0], "uuid": "floatmask"})";
    const float values[] = {254.6f, 254.9f, 255.0f, 300.0f, 0.4f, 254.0f};
    const bool expected[] = {false, false, true, true, false, false};
    for (const int factor : {1, 2}) {
        CAPTURE(factor);
        std::vector<float> mask(std::size_t(6 * factor * factor), 255.0f);
        for (int c = 0; c < 6; ++c) mask[std::size_t((factor - 1) * 6 * factor + c * factor)] = values[c];
        vcr::sources::writeTiff(dir / "mask.tif", mask.data(), "<f4", factor, 6 * factor);
        const auto qs = load_quad_from_tifxyz(dir);
        const auto& points = *qs->rawPointsPtr();
        const auto valid = qs->vertexMask();
        REQUIRE(valid.size() == cv::Size(6, 1));
        for (int c = 0; c < 6; ++c) {
            CAPTURE(c);
            CHECK((points(0, c) != cv::Vec3f(-1, -1, -1)) == expected[c]);
            CHECK((valid(0, c) != 0) == expected[c]);
        }
        CHECK(cv::countNonZero(qs->channel("mask", SURF_CHANNEL_NORESIZE) == 255) == (factor == 1 ? 2 : 6 * factor * factor - 4));
    }
    fs::remove_all(dir);
}

TEST_CASE("load_quad_from_tifxyz: missing path throws")
{
    CHECK_THROWS(load_quad_from_tifxyz("/__no__/__here__", 0));
}

TEST_CASE("load_quad_from_tifxyz: works for the other fixtures too")
{
    for (const char* name : {"20241113080880", "20241113090990"}) {
        auto seg = fixtureSegment(name);
        REQUIRE(fs::exists(seg / "meta.json"));
        auto qs = load_quad_from_tifxyz(seg.string(), 0);
        REQUIRE(qs);
        qs->ensureLoaded();
        CHECK(qs->rawPointsPtr() != nullptr);
        CHECK(qs->meta["uuid"].get<std::string>() == std::string(name));
    }
}

TEST_CASE("load_quad_from_tifxyz_region: decodes only the requested grid region")
{
    const auto seg = fixtureSegment("20241113070770");
    REQUIRE(fs::exists(seg / "meta.json"));

    QuadSurface lazy(seg);
    CHECK_FALSE(lazy.isLoaded());
    CHECK(lazy.gridSize() == cv::Size(129, 129));
    CHECK_FALSE(lazy.isLoaded());

    const cv::Rect requested(7, 11, 23, 31);
    auto full = load_quad_from_tifxyz(seg);
    auto region = load_quad_from_tifxyz_region(seg, requested);
    REQUIRE(full);
    REQUIRE(region);
    REQUIRE(region->rawPointsPtr()->size() == requested.size());
    CHECK(region->path.empty());

    const auto expected = (*full->rawPointsPtr())(requested);
    CHECK(cv::norm(expected, *region->rawPointsPtr(), cv::NORM_INF)
          == doctest::Approx(0.0));
}

TEST_CASE("load_quad_from_tifxyz_region: rejects an out-of-bounds region")
{
    const auto seg = fixtureSegment("20241113070770");
    REQUIRE(fs::exists(seg / "meta.json"));
    CHECK_THROWS(load_quad_from_tifxyz_region(seg, cv::Rect(120, 0, 20, 10)));
}
