; CHECK-LABEL: @four(
; CHECK: store volatile i32 0
; CHECK: store volatile i32 1
; CHECK: store volatile i32 2
; CHECK: store volatile i32 3
; CHECK-NOT: br i1
; CHECK: ret void
define void @four(ptr %p) {
entry:
  br label %loop
loop:
  %i = phi i32 [0, %entry], [%next, %loop]
  store volatile i32 %i, ptr %p
  %next = add nuw i32 %i, 1
  %done = icmp eq i32 %next, 4
  br i1 %done, label %exit, label %loop
exit:
  ret void
}

; CHECK-LABEL: @disabled(
; CHECK: phi i32
; CHECK: store volatile i32
; CHECK: br i1
define void @disabled(ptr %p) {
entry:
  br label %loop
loop:
  %i = phi i32 [0, %entry], [%next, %loop]
  store volatile i32 %i, ptr %p
  %next = add nuw i32 %i, 1
  %done = icmp eq i32 %next, 4
  br i1 %done, label %exit, label %loop, !llvm.loop !0
exit:
  ret void
}
!0 = distinct !{!0, !1}
!1 = !{!"llvm.loop.unroll.disable"}
