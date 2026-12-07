; ===========================================================================
; The field: cells, quadrant queries, drawing
; ===========================================================================

; q_x, q_y = quadrant: fptr at its row, Y = its column, A = the cell.
q_cell:
  lda q_y
  lsr a
  tay
  lda frow_lo,y
  sta fptr
  lda frow_hi,y
  sta fptr+1
  lda q_x
  lsr a
  tay
  lda (fptr),y
  rts

; A = cell, q_x/q_y = quadrant: A = the quadrant's mask bit in the cell.
q_bit:
  sta tmp+1
  lda q_y
  and #1
  asl a
  sta tmp
  lda q_x
  and #1
  ora tmp
  tax
  lda qbit,x
  and tmp+1
  rts

; Is quadrant q_x, q_y solid for a tank? C = 1 yes. Changes X, Y.
q_solid_tank:
  jsr q_cell
  beq @clear
  pha
  lsr a
  lsr a
  lsr a
  lsr a
  tax
  lda solid_tank,x
  beq @pull
  cmp #2
  beq @solid_pull
  pla
  jsr q_bit
  beq @clear
  sec
  rts
@solid_pull:
  pla
  sec
  rts
@pull:
  pla
@clear:
  clc
  rts

; Same for a shell.
q_solid_shell:
  jsr q_cell
  beq @clear
  pha
  lsr a
  lsr a
  lsr a
  lsr a
  tax
  lda solid_shell,x
  beq @pull
  cmp #2
  beq @solid_pull
  pla
  jsr q_bit
  beq @clear
  sec
  rts
@solid_pull:
  pla
  sec
  rts
@pull:
  pla
@clear:
  clc
  rts

; A column of quadrants q_x, q_y .. bx1 solid for a tank? C = 1 yes.
col_solid:
: jsr q_solid_tank
  bcs @rts
  lda q_y
  cmp bx1
  bcs @done
  inc q_y
  bra :-
@done:
  clc
@rts:
  rts

; nx, ny = a tank's box: is any quadrant under it solid? C = 1 yes.
box_solid:
  lda ny
  lsr a
  lsr a
  sta bx0                             ; first quadrant row
  lda ny
  clc
  adc #15
  lsr a
  lsr a
  sta cnt                             ; last row
@row:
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
  lda bx0
  sta q_y
  jsr row_solid_c
  bcs @rts
  lda bx0
  cmp cnt
  beq @clear
  inc bx0
  bra @row
@clear:
  clc
@rts:
  rts

; row_solid with a clean carry: C = 1 only when solid
row_solid_c:
: jsr q_solid_tank
  bcs @rts
  lda q_x
  cmp bx1
  beq @clear
  inc q_x
  bra :-
@clear:
  clc
@rts:
  rts

; ---------------------------------------------------------------------------
; Drawing
; ---------------------------------------------------------------------------

; A = cell value, col/row = its place: A = tile, X = attribute.
cell_gfx:
  sta dtmp
  lsr a
  lsr a
  lsr a
  lsr a
  tax
  cpx #TT_BRICK
  beq @brick
  cpx #TT_BASE
  beq @base
  lda row
  and #1
  asl a
  sta tmp
  lda col
  and #1
  ora tmp
  clc
  adc type_tile,x
  pha
  lda type_pal,x
  tax
  pla
  rts
@brick:
  lda dtmp
  and #$0F
  clc
  adc #T_BRICK
  ldx #PAL_BRICK
  rts
@base:
  lda row
  sec
  sbc #22
  asl a
  sta tmp
  lda col
  sec
  sbc #12
  ora tmp
  ldx base_dead
  beq :+
  clc
  adc #(T_BASE_DEAD - T_BASE)
: clc
  adc #T_BASE
  ldx #PAL_BASE
  rts

; col, row = field tile: draws it. Selects our descriptors.
draw_tile:
  jsr select_ours
  ldy row
  jsr row_ptr
  ldy col
  lda (fptr),y
  pha
  lda col
  clc
  adc #2
  tax
  ldy row
  iny
  jsr set_cursor
  pla
  jsr cell_gfx
  sta IDXA_PORT
  stx IDXB_PORT
  rts

; The whole play screen: frame, field, HUD.
draw_play_screen:
  jsr setup_indexes
  ldx #0
  ldy #0
  jsr set_cursor
  ; row 0: frame
  ldx #40
: jsr put_border
  dex
  bne :-
  stz row
@row:
  jsr put_border
  jsr put_border
  ldy row
  jsr row_ptr
  stz col
@cell:
  ldy col
  lda (fptr),y
  jsr cell_gfx
  sta IDXA_PORT
  stx IDXB_PORT
  inc col
  lda col
  cmp #FW
  bne @cell
  ldx #12
: jsr put_border
  dex
  bne :-
  inc row
  lda row
  cmp #FH
  bne @row
  jmp draw_hud

put_border:
  lda #UI_BORDER
  sta IDXA_PORT
  lda #(PAL_HUD | ALT)
  sta IDXB_PORT
  rts

; ---------------------------------------------------------------------------
; Damage
; ---------------------------------------------------------------------------

; q_x, q_y = quadrant hit by a shell band; A = 1 if the shell cuts steel.
; Sets bits in hitmat: 1 brick, 2 steel. Redraws the tile if it changed.
hit_quadrant:
  sta tmp+2
  lda q_x
  cmp #QW
  bcs @rts
  lda q_y
  cmp #QH
  bcs @rts
  jsr q_cell
  sty col
  beq @rts
  sta tmp+3
  and #$F0
  cmp #(TT_BRICK << 4)
  beq @brick
  cmp #(TT_STEEL << 4)
  bne @rts
  ; steel
  lda #2
  tsb hitmat
  lda tmp+2
  beq @rts
  lda #0
  bra @store
@brick:
  lda tmp+3
  jsr q_bit
  beq @rts
  lda #1
  tsb hitmat
  lda tmp+3
  jsr q_bit                           ; A = the bit again
  eor #$FF
  and tmp+3
  sta tmp+3
  and #$0F
  bne :+
  lda #0
  bra @store
: lda tmp+3
@store:
  ldy col
  sta (fptr),y
  lda q_y
  lsr a
  sta row
  jsr draw_tile
@rts:
  rts
