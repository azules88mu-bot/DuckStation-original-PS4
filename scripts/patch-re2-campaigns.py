#!/usr/bin/env python3
"""
Add a Resident Evil 2 Dual Shock campaign chooser to the DuckStation PS4
Big Picture library.

Targets the exact source layout used by NeomaMonroy/DuckStation-PS4:
RSDuck/duckstation switch-port commit a7feccf54eadf6a54bebbf90ff1b4f327716c9ec.

Run from the DuckStation-PS4 repository root after scripts/prepare-source.sh:
    python3 scripts/patch-re2-campaigns.py

The script is idempotent and refuses to modify an unexpected source version.
"""
from pathlib import Path
import os
import sys

build_root = Path(os.environ.get("PS4_BUILD_ROOT", Path.home() / "dk64-build"))
source_root = Path(os.environ.get("DS_SRC", build_root / "src" / "duckstation-nx"))
target = source_root / "src" / "core" / "fullscreen_ui.cpp"

if not target.is_file():
    sys.exit(f"ERROR: no encuentro el código fuente: {target}\n"
             "Ejecuta antes scripts/prepare-source.sh.")

source = target.read_text(encoding="utf-8")

old_list = """  const u32 count = GameList::GetEntryCount();
  s_game_list_sorted_entries.resize(count);
  for (u32 i = 0; i < count; i++)
    s_game_list_sorted_entries[i] = GameList::GetEntryByIndex(i);
"""
new_list = """  const u32 count = GameList::GetEntryCount();
  s_game_list_sorted_entries.clear();
  s_game_list_sorted_entries.reserve(count);

  // Treat the two independent Resident Evil 2 Dual Shock campaigns as one
  // library item, but only when both images are present.
  const bool has_re2_pair = GameList::GetEntryBySerial("SLUS-00748") &&
                            GameList::GetEntryBySerial("SLUS-00756");
  for (u32 i = 0; i < count; i++)
  {
    const GameList::Entry* entry = GameList::GetEntryByIndex(i);
    if (has_re2_pair && entry->serial == "SLUS-00756")
      continue; // Claire is offered by the campaign chooser on the Leon entry.
    s_game_list_sorted_entries.push_back(entry);
  }
"""

old_activate = """void FullscreenUI::HandleGameListActivate(const GameList::Entry* entry)
{
  // launch game
  if (!OpenLoadStateSelectorForGameResume(entry))
    DoStartPath(entry->path);
}
"""
new_activate = """void FullscreenUI::HandleGameListActivate(const GameList::Entry* entry)
{
  // Resident Evil 2 Dual Shock (NTSC-U): these are separate campaigns,
  // not sequential discs. Offer a direct choice instead of a disc swap.
  if (entry->serial == "SLUS-00748" || entry->serial == "SLUS-00756")
  {
    const GameList::Entry* leon_entry = GameList::GetEntryBySerial("SLUS-00748");
    const GameList::Entry* claire_entry = GameList::GetEntryBySerial("SLUS-00756");
    if (leon_entry && claire_entry)
    {
      ImGuiFullscreen::ChoiceDialogOptions options = {
        {FSUI_CSTR("Leon"), false},
        {FSUI_CSTR("Claire"), false},
      };

      OpenChoiceDialog(
        FSUI_CSTR("Resident Evil 2 - Select Campaign"), false, std::move(options),
        [leon = *leon_entry, claire = *claire_entry](s32 index, const std::string&, bool) {
          if (index == 0)
          {
            if (!OpenLoadStateSelectorForGameResume(&leon))
              DoStartPath(leon.path);
          }
          else if (index == 1)
          {
            if (!OpenLoadStateSelectorForGameResume(&claire))
              DoStartPath(claire.path);
          }
          CloseChoiceDialog();
        });
      return;
    }
  }

  // Default behaviour for every other game, and if only one RE2 image exists.
  if (!OpenLoadStateSelectorForGameResume(entry))
    DoStartPath(entry->path);
}
"""

if new_list in source and new_activate in source:
    print("El selector de RE2 ya está aplicado; no se ha cambiado nada.")
    raise SystemExit(0)

if old_list not in source:
    sys.exit("ERROR: no coincide el bloque de la lista de juegos. "
             "No he modificado el archivo; revisa que sea el commit previsto.")
if old_activate not in source:
    sys.exit("ERROR: no coincide HandleGameListActivate. "
             "No he modificado el archivo; revisa que sea el commit previsto.")

updated = source.replace(old_list, new_list, 1).replace(old_activate, new_activate, 1)
target.write_text(updated, encoding="utf-8")
print(f"Parche aplicado a: {target}")
print("La biblioteca ocultará la entrada Claire solo cuando detecte ambos CHD.")
print("Al abrir Resident Evil 2 aparecerá el selector Leon / Claire.")
