; BULWARK - a tank battle game for the Clementina 6502 computer.
;
; The SDK's generated BASIC loader (BOOT.BAS) BRUNs this program, which then
; owns the machine. Graphics, screens, songs and sound effects come from the
; card's ASSETS folder through the Clementina library.
;
; Video: background table 0, scrolled down 4 pixels during play, holds the
; frame, the 26 x 24 tile field (columns 2-27, rows 1-24) and the HUD panel
; (columns 28-39). The field draws from CHR bank 4, where the current
; region's terrain tileset is copied from MIA RAM; the frame and HUD use the
; UI bank 3 as the alternate bank. Tanks are 16 x 16 metasprites (bank 2).
; The overlay (UI bank) carries PAUSE and GAME OVER over the field.
; Audio: songs play on all four voices; sound effects borrow voice 3.
;
; DESIGN.md is the contract with the generated art, music and level data.
.setcpu "65C02"
.include "assets.inc"
.include "clementina.inc"
.include "gen/music.inc"
.import __BSS_RUN__, __BSS_SIZE__
.import cl_wait
.export game_start, frame_wait, fw_after

.ifndef CHEATS
CHEATS = 0
.endif

.include "engine/defs.s"
.include "engine/vars.s"

.segment "RODATA"
.include "gen/art.inc"
.include "gen/levels.inc"
.include "engine/tables.s"

.segment "CODE"
.include "engine/screens.s"
.include "engine/play.s"
.include "engine/field.s"
.include "engine/tanks.s"
.include "engine/shells.s"
.include "engine/items.s"
.include "engine/sprites.s"
.include "engine/hud.s"
.include "engine/system.s"
