; ---------------------------------------------------------------------------
; Zero page
; ---------------------------------------------------------------------------
.segment "ZEROPAGE"
ptr:        .res 2
ptr2:       .res 2
fptr:       .res 2                    ; field row pointer
tmp:        .res 4
seed:       .res 2
pad:        .res 1
pad_new:    .res 1
pad_prev:   .res 1
ticks:      .res 1
frames:     .res 1
text_attr:  .res 1
; quadrant queries
q_x:        .res 1
q_y:        .res 1
q_n:        .res 1
; tank being moved
nx:         .res 1
ny:         .res 1
ox:         .res 1
oy:         .res 1
tk:         .res 1                    ; tank index
; sprite emitter
e_x:        .res 2
e_y:        .res 2
e_attr:     .res 1
s_t:        .res 1
s_x:        .res 2
s_y:        .res 2
s_a:        .res 1
s_f:        .res 1                    ; bit 0 flip x, bit 1 flip y
spr_n:      .res 1
; misc scratch
cnt:        .res 1
dtmp:       .res 2
col:        .res 1
row:        .res 1
sh:         .res 1                    ; shell index
bx0:        .res 1
bx1:        .res 1
hitmat:     .res 1
ej:         .res 1
fx_aux_next: .res 1

; ---------------------------------------------------------------------------
; Variables (cleared at start)
; ---------------------------------------------------------------------------
.segment "BSS"
; tanks
k_state:    .res NTANK
k_kind:     .res NTANK
k_x:        .res NTANK
k_y:        .res NTANK
k_sub:      .res NTANK
k_dir:      .res NTANK
k_anim:     .res NTANK
k_timer:    .res NTANK
k_hp:       .res NTANK
k_bonus:    .res NTANK
k_cool:     .res NTANK
k_block:    .res NTANK                ; blocked last frame
k_moved:    .res NTANK

; shells
s_on:       .res NSHELL
s_cx:       .res NSHELL
s_cy:       .res NSHELL
s_dir:      .res NSHELL
s_fast:     .res NSHELL
s_power:    .res NSHELL

; effects
fx_kind:    .res NFX
fx_x:       .res NFX
fx_y:       .res NFX
fx_t:       .res NFX
fx_aux:     .res NFX

; the player
p_level:    .res 1                    ; 0-3
p_shield:   .res 2                    ; frames
p_slide:    .res 1                    ; pixels of ice slide left
lives:      .res 1                    ; tanks in reserve
score:      .res 3                    ; BCD, low first
top:        .res 3
life_given: .res 1
hud_dirty:  .res 1

; the stage
level:      .res 1                    ; 0-34
region:     .res 1                    ; 0-4
cur_region: .res 1                    ; region whose tileset is in bank 4, or $FF
en_queue:   .res 20                   ; enemy kinds (4-7) still to come
en_next:    .res 1                    ; index of the next to spawn
en_killed:  .res 1
en_onfield: .res 1
en_max:     .res 1
kills:      .res 4                    ; per enemy kind, for the tally
spawn_t:    .res 1
spawn_pt:   .res 1
spawn_iv:   .res 1
freeze_t:   .res 2
fence_t:    .res 2
fence_state: .res 1                   ; 0 brick, 1 steel
base_dead:  .res 1
end_t:      .res 1
over_t:     .res 1
over_row:   .res 1
result:     .res 1                    ; 0 playing, 1 cleared, 2 lost
paused:     .res 1
water_ph:   .res 1
music:      .res 1
sfx_prio:   .res 1
sfx_t:      .res 1
sel_level:  .res 1
; power-up
it_on:      .res 1
it_kind:    .res 1
it_x:       .res 1
it_y:       .res 1
it_t:       .res 2
; title
tp_x:       .res 2
tp_blink:   .res 1
spr_prev:   .res 1
cheat_n:    .res 1

; the field: 24 rows of 32 bytes (26 used), page aligned
.segment "FIELD"
fld:        .res 768
