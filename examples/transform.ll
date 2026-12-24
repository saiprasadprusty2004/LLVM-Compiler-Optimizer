; All five passes have a job in this single function.
define i32 @scale(i32 %n, i32 %scale) {
entry:
  %four = add i32 2, 2
  %identity = add i32 %scale, 0
  %unused = mul i32 %scale, 3
  %known = icmp eq i32 %four, 4
  br i1 %known, label %preheader, label %other

other:
  ret i32 -1

preheader:
  br label %loop

loop:
  %i = phi i32 [ 0, %preheader ], [ %next, %body ]
  %sum = phi i32 [ 0, %preheader ], [ %updated, %body ]
  %more = icmp ult i32 %i, %n
  br i1 %more, label %body, label %exit

body:
  %factor = mul i32 %identity, %four
  %updated = add i32 %sum, %factor
  %next = add i32 %i, 1
  br label %loop

exit:
  ret i32 %sum
}
