; CHECK-LABEL: @identities(
; CHECK-NEXT: ret i32 %x
define i32 @identities(i32 %x) {
  %a = add i32 0, %x
  %b = mul i32 %a, 1
  %c = sub i32 %b, 0
  ret i32 %c
}
; CHECK-LABEL: @keep(
; CHECK: fadd float
define float @keep(float %x) {
  %a = fadd float %x, 0.0
  ret float %a
}
