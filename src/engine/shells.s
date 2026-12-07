; ===========================================================================
; Shells
; ===========================================================================
update_shells:
  ldx #0
@each:
  stx sh
  lda s_on,x
  beq @next
  jsr shell_step
  ldx sh
  lda s_on,x
  beq @next
  lda s_fast,x
  beq @next
  jsr shell_step
@next:
  ldx sh
  inx
  cpx #NSHELL
  bne @each
  rts

; shell sh two pixels on, then what it hits
shell_step:
  ldx sh
  ldy s_dir,x
  lda dir_dx,y
  asl a
  clc
  adc s_cx,x
  sta s_cx,x
  lda dir_dy,y
  asl a
  clc
  adc s_cy,x
  sta s_cy,x
  ; front point nx, ny
  lda dir_dx,y
  asl a
  clc
  adc s_cx,x
  sta nx
  lda dir_dy,y
  asl a
  clc
  adc s_cy,x
  sta ny
  lda nx
  cmp #(FW * 8)
  bcs @edge
  lda ny
  cmp #(FH * 8)
  bcs @edge
  ; terrain: the two quadrants either side of the shell's line
  tya
  and #1
  bne @horiz
  lda ny
  lsr a
  lsr a
  sta q_y
  lda nx
  dec a
  lsr a
  lsr a
  sta q_x
  jsr q_solid_shell
  bcs @impact
  lda nx
  lsr a
  lsr a
  sta q_x
  jsr q_solid_shell
  bcs @impact
  bra @tanks
@horiz:
  lda nx
  lsr a
  lsr a
  sta q_x
  lda ny
  dec a
  lsr a
  lsr a
  sta q_y
  jsr q_solid_shell
  bcs @impact
  lda ny
  lsr a
  lsr a
  sta q_y
  jsr q_solid_shell
  bcs @impact
@tanks:
  jsr shell_tanks
  bcs @rts
  jmp shell_shells
@edge:
  jsr shell_pop
  lda sh
  cmp #2
  bcs @rts
  lda #SFX_ID_STEEL
  jmp sfx
@impact:
  ; fptr/Y still hold the cell: the Beacon?
  lda (fptr),y
  and #$F0
  cmp #(TT_BASE << 4)
  bne :+
  jsr shell_pop
  jmp destroy_base
: jsr shell_damage
  jsr shell_pop
@rts:
  rts

; shell sh ends with a small burst at its place
shell_pop:
  ldx sh
  stz s_on,x
  lda s_cx,x
  sec
  sbc #8
  bcs :+
  lda #0
: pha
  lda s_cy,x
  sec
  sbc #8
  bcs :+
  lda #0
: tay
  plx
  lda #FX_SMALL
  jmp fx_add

; Cuts the band of 16 pixels across shell sh's path at q_x/q_y's layer.
shell_damage:
  stz hitmat
  ldx sh
  lda s_dir,x
  and #1
  bne @horiz
  ; vertical: row q_y, columns (cx - 8) / 4 .. (cx + 7) / 4
  jsr @hband
  ldx sh
  lda s_power,x
  beq @sound
  ldy s_dir,x
  lda q_y
  clc
  adc dir_dy,y
  sta q_y
  jsr @hband
  bra @sound
@horiz:
  jsr @vband
  ldx sh
  lda s_power,x
  beq @sound
  ldy s_dir,x
  lda q_x
  clc
  adc dir_dx,y
  sta q_x
  jsr @vband
@sound:
  lda sh
  cmp #2
  bcs @rts
  lda hitmat
  lsr a
  bcc :+
  lda #SFX_ID_BRICK
  jmp sfx
: lsr a
  bcc @rts
  ldx sh
  lda s_power,x
  bne :+
  lda #SFX_ID_STEEL
  jmp sfx
: lda #SFX_ID_BRICK
  jmp sfx
@rts:
  rts
@hband:
  ldx sh
  lda s_cx,x
  sec
  sbc #8
  bcs :+
  lda #0
: lsr a
  lsr a
  sta q_x
  lda s_cx,x
  clc
  adc #7
  lsr a
  lsr a
  sta bx1
: ldx sh
  lda s_power,x
  jsr hit_quadrant
  lda q_x
  cmp bx1
  bcs :+
  inc q_x
  bra :-
: rts
@vband:
  ldx sh
  lda s_cy,x
  sec
  sbc #8
  bcs :+
  lda #0
: lsr a
  lsr a
  sta q_y
  lda s_cy,x
  clc
  adc #7
  lsr a
  lsr a
  sta bx1
: ldx sh
  lda s_power,x
  jsr hit_quadrant
  lda q_y
  cmp bx1
  bcs :+
  inc q_y
  bra :-
: rts

; Does shell sh hit a tank? C = 1 yes (handled).
shell_tanks:
  ldx sh
  cpx #2
  bcs @enemy_shell
  ldy #1
@each:
  lda k_state,y
  cmp #KS_ALIVE
  bne @next
  lda s_cx,x
  sec
  sbc k_x,y
  cmp #16
  bcs @next
  lda s_cy,x
  sec
  sbc k_y,y
  cmp #16
  bcs @next
  phy
  jsr shell_pop
  ply
  jsr enemy_hit
  sec
  rts
@next:
  iny
  cpy #NTANK
  bne @each
  clc
  rts
@enemy_shell:
  lda k_state
  cmp #KS_ALIVE
  bne @miss
  lda s_cx,x
  sec
  sbc k_x
  cmp #16
  bcs @miss
  lda s_cy,x
  sec
  sbc k_y
  cmp #16
  bcs @miss
  jsr shell_pop
  lda p_shield
  ora p_shield+1
  bne :+
  jsr kill_player
: sec
  rts
@miss:
  clc
  rts

; Shells of the two sides cancel when they meet.
shell_shells:
  ldx sh
  ldy #0
  cpx #2
  bcc @others
  ; an enemy shell: against the player's two
@each:
  lda s_on,y
  beq @next
  jsr @near
  bcs @hit
@next:
  iny
  cpy #2
  bne @each
  rts
@others:
  ldy #2
: lda s_on,y
  beq :+
  jsr @near
  bcs @hit
: iny
  cpy #NSHELL
  bne :--
  rts
@hit:
  lda #0
  sta s_on,y
  stz s_on,x
  rts
; C = 1 if shells X and Y are within 5 px
@near:
  lda s_cx,x
  sec
  sbc s_cx,y
  bcs :+
  eor #$FF
  inc a
: cmp #6
  bcs @far
  lda s_cy,x
  sec
  sbc s_cy,y
  bcs :+
  eor #$FF
  inc a
: cmp #6
  bcs @far
  sec
  rts
@far:
  clc
  rts

; ---------------------------------------------------------------------------
; Hits
; ---------------------------------------------------------------------------

; Y = enemy hit by the player's shell
enemy_hit:
  lda k_bonus,y
  beq :+
  lda #0
  sta k_bonus,y
  phy
  jsr spawn_item
  ply
: lda k_hp,y
  cmp #2
  bcc @destroy
  dec a
  sta k_hp,y
  lda #SFX_ID_STEEL
  jmp sfx
@destroy:
  lda k_kind,y
  sec
  sbc #4
  tax
  inc kills,x
  phx
  phy
  lda kind_pts + 4,x
  jsr add_points
  ply
  plx
  jsr enemy_boom
  lda #SFX_ID_BOOM
  jmp sfx

; Y = enemy, X = points index or $FF: big explosion, gone from the field
enemy_boom:
  stx fx_aux_next
  sty ej
  ldx k_x,y
  lda k_y,y
  tay
  lda #FX_BIG
  jsr fx_add
  ldy ej
  lda #KS_NONE
  sta k_state,y
  dec en_onfield
  inc en_killed
  rts

; Every enemy on the field explodes (power-up and cheat).
blast_all:
  ldy #1
@each:
  lda k_state,y
  cmp #KS_ALIVE
  bne @next
  lda k_kind,y
  sec
  sbc #4
  tax
  inc kills,x
  ldx #$FF
  phy
  jsr enemy_boom
  ply
@next:
  iny
  cpy #NTANK
  bne @each
  lda #SFX_ID_BOOM
  jmp sfx

kill_player:
  lda k_y
  tay
  ldx k_x
  lda #$FF
  sta fx_aux_next
  lda #FX_BIG
  jsr fx_add
  lda #SFX_ID_BIGBOOM
  jsr sfx
  stz p_level
  stz k_kind
  stz p_shield
  stz p_shield+1
  stz p_slide
  lda over_t
  bne @gone
  lda lives
  bne :+
@gone:
  stz k_state
  jmp game_over_start
: dec lives
  lda #1
  sta hud_dirty
  lda #KS_WAIT
  sta k_state
  lda #60
  sta k_timer
  rts

destroy_base:
  lda base_dead
  bne @rts
  inc base_dead
  lda #22
  sta row
  lda #12
  sta col
  jsr draw_tile
  inc col
  jsr draw_tile
  inc row
  jsr draw_tile
  dec col
  jsr draw_tile
  lda #$FF
  sta fx_aux_next
  ldx #BASE_X
  ldy #BASE_Y
  lda #FX_BIG
  jsr fx_add
  lda #SFX_ID_BIGBOOM
  jsr sfx
  jmp game_over_start
@rts:
  rts
