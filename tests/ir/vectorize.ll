; CHECK-LABEL: @add_one(
; CHECK: load <{{[0-9]+}} x i32>
; CHECK: add <{{[0-9]+}} x i32>
; CHECK: store <{{[0-9]+}} x i32>
define void @add_one(ptr %a, i64 %n) {
entry:
  %empty = icmp eq i64 %n, 0
  br i1 %empty, label %exit, label %loop
loop:
  %i = phi i64 [0, %entry], [%next, %loop]
  %p = getelementptr inbounds i32, ptr %a, i64 %i
  %v = load i32, ptr %p, align 4
  %result = add i32 %v, 1
  store i32 %result, ptr %p, align 4
  %next = add nuw i64 %i, 1
  %done = icmp eq i64 %next, %n
  br i1 %done, label %exit, label %loop
exit:
  ret void
}

; CHECK-LABEL: @observable(
; CHECK-NOT: <{{[0-9]+}} x i32>
; CHECK: store volatile i32
; CHECK: ret void
define void @observable(ptr %a) {
entry:
  br label %loop
loop:
  %i = phi i32 [0, %entry], [%next, %loop]
  store volatile i32 %i, ptr %a
  %next = add i32 %i, 1
  %done = icmp eq i32 %next, 256
  br i1 %done, label %exit, label %loop
exit:
  ret void
}
