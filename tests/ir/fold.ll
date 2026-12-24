; CHECK-LABEL: @wrap(
; CHECK-NEXT: ret i8 0
define i8 @wrap() {
  %x = add i8 255, 1
  ret i8 %x
}
; CHECK-LABEL: @flagged(
; CHECK: add nsw i8 127, 1
define i8 @flagged() {
  %x = add nsw i8 127, 1
  ret i8 %x
}
