declare i32 @putchar(i32)
; CHECK-LABEL: @unused(
; CHECK-NOT: mul
; CHECK-NOT: add
; CHECK: call i32 @putchar
; CHECK: ret i32 %x
define i32 @unused(i32 %x) {
  %one = mul i32 %x, 9
  %two = add i32 %one, %one
  %call = call i32 @putchar(i32 65)
  ret i32 %x
}
