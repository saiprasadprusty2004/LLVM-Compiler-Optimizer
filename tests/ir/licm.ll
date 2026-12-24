; CHECK-LABEL: @loop(
; CHECK: entry:
; CHECK-NEXT: %factor = mul i32 %scale, 4
; CHECK-NEXT: br label %header
; CHECK: body:
; CHECK: %varying = mul i32 %i, 4
; CHECK: %unsafe = udiv i32 %scale, %n
define i32 @loop(i32 %scale, i32 %n) {
entry:
  br label %header
header:
  %i = phi i32 [ 0, %entry ], [ %next, %body ]
  %sum = phi i32 [ 0, %entry ], [ %total, %body ]
  %more = icmp ult i32 %i, %n
  br i1 %more, label %body, label %done
body:
  %factor = mul i32 %scale, 4
  %varying = mul i32 %i, 4
  %unsafe = udiv i32 %scale, %n
  %a = add i32 %varying, %factor
  %b = add i32 %a, %unsafe
  %total = add i32 %sum, %b
  %next = add i32 %i, 1
  br label %header
done:
  ret i32 %sum
}
