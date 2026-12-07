; ---------------------------------------------------------------------------
; Constants
; ---------------------------------------------------------------------------
FW          = 26                      ; field width in tiles
FH          = 24                      ; field height in tiles
FPX         = 16                      ; screen x of field x 0
FPY         = 4                       ; screen y of field y 0 (scroll 0, 4)
MAXX        = FW * 8 - 16             ; highest tank x (192)
MAXY        = FH * 8 - 16             ; highest tank y (176)
QW          = FW * 2                  ; quadrant columns (52)
QH          = FH * 2                  ; quadrant rows (48)

; field cell values: type << 4 | quadrant mask
TT_EMPTY    = 0
TT_BRICK    = 1
TT_STEEL    = 2
TT_WATER    = 3
TT_TREES    = 4
TT_ICE      = 5
TT_BASE     = 6
C_BRICK     = $1F
C_STEEL     = $2F
C_BASE      = $6F

; fixed places (pixels, field coordinates)
BASE_X      = 96
BASE_Y      = 176
PSPAWN_X    = 64
PSPAWN_Y    = 176

NT0         = MIA_VIDEO_BG_NT_OFFSET   ; table 0 tiles ($0C200)
AT0         = MIA_VIDEO_BG_ATTR_OFFSET ; table 0 attributes ($0E140)
OVNT        = MIA_VIDEO_OVERLAY_NT_OFFSET
OVAT        = MIA_VIDEO_OVERLAY_ATTR_OFFSET
OAM         = MIA_VIDEO_OAM_OFFSET
PAL_RAM     = $000100
IDX_T       = $00                     ; our descriptors: tiles (window A)
IDX_C       = $01                     ; attributes (window B)
IDX_S       = $02                     ; OAM stream (window A)
IDX_P       = $03                     ; palette RAM (window A)

ALT         = $80                     ; background attribute: alternate CHR bank
PRIO        = $40                     ; background attribute: over sprites
SP_FLIPX    = $20                     ; sprite attribute bits
SP_FLIPY    = $40

SPR_MAX     = 200                     ; OAM records the renderer scans

; tanks: 0 player, 1-5 enemies
NTANK       = 6
KS_NONE     = 0
KS_SPAWN    = 1                       ; sparkle, then alive
KS_ALIVE    = 2
KS_WAIT     = 3                       ; player: waiting to respawn
SPAWN_T     = 64                      ; frames of the spawn sparkle

; shells: 0-1 the player's, 1 + n enemy n's
NSHELL      = 7

; effects
NFX         = 8
FX_NONE     = 0
FX_SMALL    = 1
FX_BIG      = 2
FX_POINTS   = 3

; directions
DIR_UP      = 0
DIR_RIGHT   = 1
DIR_DOWN    = 2
DIR_LEFT    = 3

; power-ups
IT_STAR     = 0
IT_BLAST    = 1
IT_SHIELD   = 2
IT_WALL     = 3
IT_FREEZE   = 4
IT_LIFE     = 5

VOICE_SFX   = 3
SIGNATURE   = $0280                   ; 'B','W', mode for checks/automation

; modes (SIGNATURE+2)
MODE_TITLE  = 1
MODE_PLAY   = 2
MODE_INTRO  = 3
MODE_OVER   = 4
MODE_END    = 5
MODE_SELECT = 6
MODE_TALLY  = 7

; music
MUS_NONE    = 0
MUS_TITLE   = 1
MUS_START   = 2
MUS_BATTLE  = 3                       ; .. MUS_BATTLE + 4
MUS_TALLY   = 8
MUS_OVER    = 9
MUS_ENDING  = 10

; sound effects, with priorities
SFX_ID_FIRE    = 0
SFX_ID_BRICK   = 1
SFX_ID_STEEL   = 2
SFX_ID_BOOM    = 3
SFX_ID_BIGBOOM = 4
SFX_ID_APPEAR  = 5
SFX_ID_PICKUP  = 6
SFX_ID_LIFE    = 7
SFX_ID_PAUSE   = 8
SFX_ID_SELECT  = 9
SFX_ID_TICK    = 10

; HUD (table columns / rows)
HUD_ICON_COL = 33                     ; reserve icons: 2 columns from here
HUD_ICON_ROW = 3                      ; 10 rows
HUD_LIVES_ROW = 15
HUD_FLAG_ROW = 18
HUD_SCORE_ROW = 22

; timings (frames)
SHIELD_RESPAWN = 180
SHIELD_ITEM = 600
FREEZE_T    = 600
FENCE_T     = 1080
END_T       = 200                     ; after the last enemy falls
OVER_T      = 240                     ; game over sequence
