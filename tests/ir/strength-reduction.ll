; CHECK-LABEL: @powers(
; CHECK: %a = shl i32 %x, 4
; CHECK: %b = lshr i32 %a, 2
; CHECK: %c = and i32 %b, 7
define i32 @powers(i32 %x) {
  %a = mul i32 16, %x
  %b = udiv i32 %a, 4
  %c = urem i32 %b, 8
  ret i32 %c
}

; CHECK-LABEL: @keep(
; CHECK: mul nsw i32 %x, 4
; CHECK: udiv exact i32 %a, 2
; CHECK: sdiv i32 %b, 8
; CHECK: urem i32 %c, 5
define i32 @keep(i32 %x) {
  %a = mul nsw i32 %x, 4
  %b = udiv exact i32 %a, 2
  %c = sdiv i32 %b, 8
  %d = urem i32 %c, 5
  ret i32 %d
}
