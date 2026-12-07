; ===========================================================================
; Tanks
; ===========================================================================
dir_pad:    .byte CL_PAD_UP, CL_PAD_RIGHT, CL_PAD_DOWN, CL_PAD_LEFT

update_player:
  ldx #0
  stx tk
  lda k_state
  cmp #KS_WAIT
  bne :+
  dec k_timer
  bne @rts
  jmp spawn_player
: cmp #KS_SPAWN
  bne :+
  jmp spawn_tick
: cmp #KS_ALIVE
  bne @rts
  lda over_t
  bne @stop
  lda k_cool
  beq :+
  dec k_cool
: lda pad_new
  and #(CL_PAD_A | CL_PAD_B)
  beq :+
  jsr player_fire
: jsr pad_dir
  bmi @nodir
  ldx #0
  jsr turn_tank
  jsr on_ice
  lda #0
  bcc :+
  lda #20
: sta p_slide
  ldx #0
  jmp move_tank
@nodir:
  lda p_slide
  beq @stop
  ldx #0
  jsr move_tank
  lda k_block
  bne @noslide
  lda p_slide
  sec
  sbc k_moved
  bcs :+
  lda #0
: sta p_slide
  rts
@noslide:
  stz p_slide
@stop:
  stz k_moved
@rts:
  rts

; A = the direction the pad asks for, or $FF. Newly pressed wins, then the
; direction already held.
pad_dir:
  lda pad_new
  and #$0F
  bne pick_dir
  lda pad
  and #$0F
  beq @none
  ldx k_dir
  and dir_pad,x
  beq :+
  txa
  rts
: lda pad
  and #$0F
  bra pick_dir
@none:
  lda #$FF
  rts
; A = pad direction bits: the first of up, down, left, right
pick_dir:
  lsr a
  bcc :+
  lda #DIR_UP
  rts
: lsr a
  bcc :+
  lda #DIR_DOWN
  rts
: lsr a
  bcc :+
  lda #DIR_LEFT
  rts
: lda #DIR_RIGHT
  rts

; C = 1 if the player's centre is on ice
on_ice:
  lda k_y
  clc
  adc #8
  lsr a
  lsr a
  lsr a
  tay
  jsr row_ptr
  lda k_x
  clc
  adc #8
  lsr a
  lsr a
  lsr a
  tay
  lda (fptr),y
  and #$F0
  cmp #(TT_ICE << 4)
  beq :+
  clc
  rts
: sec
  rts

; X = tank in its sparkle
spawn_tick:
  dec k_timer,x
  bne @rts
  lda #KS_ALIVE
  sta k_state,x
  lda #12
  sta k_timer,x
  cpx #0
  bne @rts
  lda #<SHIELD_RESPAWN
  sta p_shield
  lda #>SHIELD_RESPAWN
  sta p_shield+1
@rts:
  rts

; ---------------------------------------------------------------------------
; Movement
; ---------------------------------------------------------------------------

; X = tank (= tk), A = direction: turns it. A quarter turn snaps the old
; axis to the 8-pixel grid when the tank fits there.
turn_tank:
  cmp k_dir,x
  beq @rts
  pha
  eor k_dir,x
  and #1
  beq @set                            ; straight back: no snap
  lda k_x,x
  sta nx
  lda k_y,x
  sta ny
  lda k_dir,x
  and #1
  bne @snapx
  ; was vertical: snap y
  lda ny
  sta ox
  clc
  adc #4
  and #$F8
  cmp ox
  beq @set
  sta ny
  jsr box_solid
  bcc @ok
  lda ox
  and #$F8
  sta ny
  jsr box_solid
  bcs @set
@ok:
  ldx tk
  lda nx
  sta k_x,x
  lda ny
  sta k_y,x
  bra @set
@snapx:
  lda nx
  sta ox
  clc
  adc #4
  and #$F8
  cmp ox
  beq @set
  sta nx
  jsr box_solid
  bcc @ok
  lda ox
  and #$F8
  sta nx
  jsr box_solid
  bcc @ok
@set:
  ldx tk
  pla
  sta k_dir,x
@rts:
  rts

; X = tank (= tk): moves it at its speed.
move_tank:
  ldy k_kind,x
  lda kind_speed,y
  clc
  adc k_sub,x
  pha
  and #$0F
  sta k_sub,x
  pla
  lsr a
  lsr a
  lsr a
  lsr a
  sta bx0                             ; pixel steps this frame
  stz k_moved,x
  stz k_block,x
  beq @rts
@step:
  jsr step_tank
  bcs @blocked
  ldx tk
  inc k_moved,x
  inc k_anim,x
  dec bx0
  bne @step
@rts:
  rts
@blocked:
  ldx tk
  lda #1
  sta k_block,x
  stz k_sub,x
  rts

; tank tk one pixel along its direction. C = 1 when blocked.
step_tank:
  ldx tk
  lda k_x,x
  sta ox
  sta nx
  lda k_y,x
  sta oy
  sta ny
  lda k_dir,x
  beq @up
  cmp #DIR_DOWN
  beq @down
  cmp #DIR_LEFT
  beq @left
  ; right
  lda nx
  cmp #MAXX
  bcs @blocked
  inc nx
  lda nx
  and #3
  cmp #1
  bne @tanks
  lda nx
  clc
  adc #15
  bra @vert
@left:
  lda nx
  beq @blocked
  dec nx
  lda nx
  and #3
  cmp #3
  bne @tanks
  lda nx
@vert:
  lsr a
  lsr a
  sta q_x
  jsr vspan
  jsr col_solid
  bcs @blocked
  bra @tanks
@up:
  lda ny
  beq @blocked
  dec ny
  lda ny
  and #3
  cmp #3
  bne @tanks
  lda ny
  bra @horiz
@down:
  lda ny
  cmp #MAXY
  bcs @blocked
  inc ny
  lda ny
  and #3
  cmp #1
  bne @tanks
  lda ny
  clc
  adc #15
@horiz:
  lsr a
  lsr a
  sta q_y
  jsr hspan
  jsr row_solid_c
  bcs @blocked
@tanks:
  jsr tank_overlap
  bcs @blocked
  ldx tk
  lda nx
  sta k_x,x
  lda ny
  sta k_y,x
  clc
  rts
@blocked:
  sec
  rts

; q_x .. bx1 = the quadrant columns under nx .. nx + 15
hspan:
  lda nx
  lsr a
  lsr a
  sta q_x
  lda nx
  clc
  adc #15
  lsr a
  lsr a
  sta bx1
  rts

; q_y .. bx1 = the quadrant rows under ny .. ny + 15
vspan:
  lda ny
  lsr a
  lsr a
  sta q_y
  lda ny
  clc
  adc #15
  lsr a
  lsr a
  sta bx1
  rts

; Does tank tk at nx, ny run into another tank it was not already touching?
; C = 1 yes.
tank_overlap:
  ldx #0
@each:
  cpx tk
  beq @next
  lda k_state,x
  cmp #KS_SPAWN
  beq @test
  cmp #KS_ALIVE
  bne @next
@test:
  lda nx
  sec
  sbc k_x,x
  bcs :+
  eor #$FF
  inc a
: cmp #16
  bcs @next
  lda ny
  sec
  sbc k_y,x
  bcs :+
  eor #$FF
  inc a
: cmp #16
  bcs @next
  ; touching at the new place; was it already?
  lda ox
  sec
  sbc k_x,x
  bcs :+
  eor #$FF
  inc a
: cmp #16
  bcs @hit
  lda oy
  sec
  sbc k_y,x
  bcs :+
  eor #$FF
  inc a
: cmp #16
  bcs @hit
@next:
  inx
  cpx #NTANK
  bne @each
  clc
  rts
@hit:
  sec
  rts

; ---------------------------------------------------------------------------
; Enemies
; ---------------------------------------------------------------------------
update_enemies:
  ldx #1
@each:
  stx tk
  lda k_state,x
  cmp #KS_SPAWN
  bne :+
  jsr spawn_tick
  bra @next
: cmp #KS_ALIVE
  bne @next
  jsr enemy_ai
@next:
  ldx tk
  inx
  cpx #NTANK
  bne @each
  rts

enemy_ai:
  lda freeze_t
  ora freeze_t+1
  beq :+
  stz k_moved,x
  rts
: lda k_cool,x
  beq :+
  dec k_cool,x
: dec k_timer,x
  bne :+
  jsr think
: ldx tk
  jsr move_tank
  ldx tk
  lda k_block,x
  beq @fire
  jsr rand
  cmp #36
  bcs @fire
  jsr think_blocked
@fire:
  ldx tk
  lda k_cool,x
  bne @rts
  ldy tk
  lda s_on + 1,y
  bne @rts
  lda level
  lsr a
  lsr a
  ldy k_kind,x
  clc
  adc kind_fire,y
  ldy k_block,x
  beq :+
  asl a
  asl a
: sta tmp+2
  jsr rand
  cmp tmp+2
  bcs @rts
  ldx tk
  txa
  tay
  iny
  jmp tank_fire
@rts:
  rts

; Picks a new heading for tank tk, mostly toward the Beacon and downhill.
think:
  jsr rand
  and #63
  clc
  adc #24
  ldx tk
  sta k_timer,x
  jsr rand
  and #7
  cmp #2
  bcc @base
  beq @player
  cmp #3
  beq @random
  cmp #6
  bcc @down
  beq @left
  lda #DIR_RIGHT
  bra @set
@left:
  lda #DIR_LEFT
  bra @set
@down:
  lda #DIR_DOWN
  bra @set
@random:
  jsr rand
  and #3
  bra @set
@player:
  lda k_state
  cmp #KS_ALIVE
  bne @base
  lda k_x
  sta tmp+2
  lda k_y
  sta tmp+3
  jsr toward
  bra @set
@base:
  lda #BASE_X
  sta tmp+2
  lda #BASE_Y
  sta tmp+3
  jsr toward
@set:
  ldx tk
  jmp turn_tank

; After running into something.
think_blocked:
  jsr rand
  and #31
  clc
  adc #16
  ldx tk
  sta k_timer,x
  jsr rand
  and #3
  beq @base
  cmp #1
  beq @random
  cmp #2
  beq @cw
  lda k_dir,x
  clc
  adc #3
  and #3
  bra @set
@cw:
  lda k_dir,x
  inc a
  and #3
  bra @set
@random:
  jsr rand
  and #3
  bra @set
@base:
  lda #BASE_X
  sta tmp+2
  lda #BASE_Y
  sta tmp+3
  jsr toward
@set:
  ldx tk
  jmp turn_tank

; tmp+2, tmp+3 = target: A = a direction from tank tk toward it.
toward:
  ldx tk
  ; horizontal
  lda tmp+2
  sec
  sbc k_x,x
  ldy #DIR_RIGHT
  bcs :+
  eor #$FF
  inc a
  ldy #DIR_LEFT
: sta dtmp                            ; |dx|
  sty col
  lda tmp+3
  sec
  sbc k_y,x
  ldy #DIR_DOWN
  bcs :+
  eor #$FF
  inc a
  ldy #DIR_UP
: sta dtmp+1                          ; |dy|
  sty row
  lda dtmp
  cmp #8
  bcc @vertical
  lda dtmp+1
  cmp #8
  bcc @horizontal
  jsr rand
  and #1
  beq @vertical
@horizontal:
  lda col
  rts
@vertical:
  lda row
  rts

; ---------------------------------------------------------------------------
; Firing
; ---------------------------------------------------------------------------
player_fire:
  lda k_cool
  bne @rts
  ldy #0
  lda s_on
  beq @fire
  lda p_level
  cmp #2
  bcc @rts
  ldy #1
  lda s_on+1
  bne @rts
@fire:
  ldx #0
  jsr tank_fire
  lda #SFX_ID_FIRE
  jmp sfx
@rts:
  rts

; X = tank, Y = shell slot: fires.
tank_fire:
  lda #1
  sta s_on,y
  lda k_dir,x
  sta s_dir,y
  lda k_x,x
  clc
  adc #8
  sta s_cx,y
  lda k_y,x
  clc
  adc #8
  sta s_cy,y
  lda k_dir,x
  beq @up
  cmp #DIR_DOWN
  beq @down
  cmp #DIR_LEFT
  beq @left
  lda s_cx,y
  clc
  adc #6
  sta s_cx,y
  bra @kind
@left:
  lda s_cx,y
  sec
  sbc #6
  sta s_cx,y
  bra @kind
@up:
  lda s_cy,y
  sec
  sbc #6
  sta s_cy,y
  bra @kind
@down:
  lda s_cy,y
  clc
  adc #6
  sta s_cy,y
@kind:
  lda #0
  sta s_power,y
  cpx #0
  bne @enemy
  phy
  ldy p_level
  lda kind_fast,y
  ply
  sta s_fast,y
  lda p_level
  cmp #3
  bne :+
  lda #1
  sta s_power,y
: lda #10
  sta k_cool,x
  rts
@enemy:
  phy
  ldy k_kind,x
  lda kind_fast,y
  ply
  sta s_fast,y
  lda #40
  sta k_cool,x
  rts
