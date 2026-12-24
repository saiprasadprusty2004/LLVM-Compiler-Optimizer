; CHECK-LABEL: @known(
; CHECK-NOT: br i1
; CHECK-NOT: no:
; CHECK: ret i32 12
define i32 @known() {
entry:
  %condition = icmp eq i32 3, 3
  br i1 %condition, label %yes, label %no
yes:
  br label %join
no:
  br label %join
join:
  %x = phi i32 [ 12, %yes ], [ 0, %no ]
  ret i32 %x
}
; CHECK-LABEL: @unknown(
; CHECK: br i1 %flag
; CHECK: phi i32
define i32 @unknown(i1 %flag) {
entry:
  br i1 %flag, label %yes, label %no
yes:
  br label %join
no:
  br label %join
join:
  %x = phi i32 [ 12, %yes ], [ 0, %no ]
  ret i32 %x
}
