#pragma once

#include <QString>
#include <QStringList>

#include <filesystem>

class QuadSurface;

// Optional hole filling by an external command (e.g. vc-holefill, a global
// solver that fits all nearby sheets at once). Off unless the command is set
// (vc3d::settings::tools::EXTERNAL_HOLEFILL_COMMAND). The command is run as
//   <command> fill <in.tifxyz> <out.tifxyz> <arguments>
// and must write the input grid back with the holes filled and a "holefill"
// channel per cell: 0 untouched, 1 filled, 2 no surface found, 3 skipped,
// 4 filled but flagged by the tool's own QA check.
namespace vc3d::holefill {

inline constexpr const char* CHANNEL = "holefill";
enum Code : unsigned char { UNTOUCHED = 0, FILLED = 1, NOT_FOUND = 2, SKIPPED = 3, FLAGGED = 4 };

// The configured command (program first); empty when the switch is off.
QStringList configuredCommand();
// The full argument list after the program.
QStringList arguments(const QStringList& command, const QString& in, const QString& out, const QString& extra);
// Write the surface's grid (points and scale only) as the tool's input.
void writeInput(QuadSurface& surface, const std::filesystem::path& in);

struct Applied {
    int filled = 0;   // cells given coordinates (codes 1 and 4)
    int flagged = 0;  // of those, code 4
};
// Copy the tool's fills into the surface's missing cells, keep its codes as
// the "holefill" channel and mark the filled cells valid in "mask". Cells
// that are valid or hidden (masked vertices) in `surface` are left alone.
// Throws when the output does not match the surface's grid.
Applied applyOutput(QuadSurface& surface, const std::filesystem::path& out);

} // namespace vc3d::holefill
