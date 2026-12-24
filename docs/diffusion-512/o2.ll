; ModuleID = 'diffusion.cpp'
source_filename = ".\\benchmarks/diffusion.cpp"
target datalayout = "e-m:w-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-f80:128-n8:16:32:64-S128"
target triple = "x86_64-w64-windows-gnu"

@_ZN12_GLOBAL__N_16plateAE = internal unnamed_addr global [512 x [512 x i32]] zeroinitializer, align 64
@_ZN12_GLOBAL__N_16plateBE = internal unnamed_addr global [512 x [512 x i32]] zeroinitializer, align 64
@.str = private unnamed_addr constant [36 x i8] c"total=%llu weighted=%llu center=%u\0A\00", align 1

; Function Attrs: mustprogress nofree norecurse nounwind uwtable
define dso_local noundef range(i32 0, 3) i32 @main(i32 noundef %argc, ptr nofree noundef readonly captures(none) %argv) local_unnamed_addr #0 {
entry:
  %end.i3 = alloca ptr, align 8
  %end.i = alloca ptr, align 8
  %cmp = icmp sgt i32 %argc, 1
  br i1 %cmp, label %cond.true, label %cond.end6

cond.true:                                        ; preds = %entry
  %arrayidx = getelementptr inbounds nuw i8, ptr %argv, i64 8
  %0 = load ptr, ptr %arrayidx, align 8, !tbaa !12
  call void @llvm.lifetime.start.p0(ptr nonnull %end.i) #4
  store ptr null, ptr %end.i, align 8, !tbaa !12
  %call.i = call i32 @strtoul(ptr noundef %0, ptr noundef nonnull %end.i, i32 noundef 10)
  %1 = load ptr, ptr %end.i, align 8, !tbaa !12
  %cmp.i = icmp eq ptr %1, %0
  br i1 %cmp.i, label %cond.end, label %lor.lhs.false.i

lor.lhs.false.i:                                  ; preds = %cond.true
  %2 = load i8, ptr %1, align 1, !tbaa !15
  %tobool.i = icmp ne i8 %2, 0
  %3 = add i32 %call.i, -10001
  %4 = icmp ult i32 %3, -10000
  %or.cond1.i = select i1 %tobool.i, i1 true, i1 %4
  %spec.select.i = select i1 %or.cond1.i, i32 0, i32 %call.i
  br label %cond.end

cond.end:                                         ; preds = %lor.lhs.false.i, %cond.true
  %retval.0.i = phi i32 [ 0, %cond.true ], [ %spec.select.i, %lor.lhs.false.i ]
  call void @llvm.lifetime.end.p0(ptr nonnull %end.i) #4
  %cmp1.not = icmp eq i32 %argc, 2
  br i1 %cmp1.not, label %cond.end6, label %cond.true2

cond.true2:                                       ; preds = %cond.end
  %arrayidx3 = getelementptr inbounds nuw i8, ptr %argv, i64 16
  %5 = load ptr, ptr %arrayidx3, align 8, !tbaa !12
  call void @llvm.lifetime.start.p0(ptr nonnull %end.i3) #4
  store ptr null, ptr %end.i3, align 8, !tbaa !12
  %call.i4 = call i32 @strtoul(ptr noundef %5, ptr noundef nonnull %end.i3, i32 noundef 10)
  %6 = load ptr, ptr %end.i3, align 8, !tbaa !12
  %cmp.i5 = icmp eq ptr %6, %5
  br i1 %cmp.i5, label %_ZN12_GLOBAL__N_15parseEPKcj.exit11, label %lor.lhs.false.i6

lor.lhs.false.i6:                                 ; preds = %cond.true2
  %7 = load i8, ptr %6, align 1, !tbaa !15
  %tobool.i7 = icmp ne i8 %7, 0
  %8 = add i32 %call.i4, -16
  %9 = icmp ult i32 %8, -15
  %or.cond1.i8 = select i1 %tobool.i7, i1 true, i1 %9
  %spec.select.i9 = select i1 %or.cond1.i8, i32 0, i32 %call.i4
  br label %_ZN12_GLOBAL__N_15parseEPKcj.exit11

_ZN12_GLOBAL__N_15parseEPKcj.exit11:              ; preds = %cond.true2, %lor.lhs.false.i6
  %retval.0.i10 = phi i32 [ 0, %cond.true2 ], [ %spec.select.i9, %lor.lhs.false.i6 ]
  call void @llvm.lifetime.end.p0(ptr nonnull %end.i3) #4
  br label %cond.end6

cond.end6:                                        ; preds = %entry, %cond.end, %_ZN12_GLOBAL__N_15parseEPKcj.exit11
  %cond14 = phi i32 [ %retval.0.i, %_ZN12_GLOBAL__N_15parseEPKcj.exit11 ], [ %retval.0.i, %cond.end ], [ 512, %entry ]
  %cond7 = phi i32 [ %retval.0.i10, %_ZN12_GLOBAL__N_15parseEPKcj.exit11 ], [ 7, %cond.end ], [ 7, %entry ]
  %tobool = icmp eq i32 %cond14, 0
  %tobool8 = icmp eq i32 %cond7, 0
  %cmp10 = icmp sgt i32 %argc, 3
  %10 = or i1 %cmp10, %tobool8
  %or.cond1 = or i1 %tobool, %10
  br i1 %or.cond1, label %cleanup.cont, label %for.cond12.preheader

for.cond12.preheader:                             ; preds = %cond.end6, %for.inc22
  %indvars.iv25 = phi i64 [ %indvars.iv.next26, %for.inc22 ], [ 1, %cond.end6 ]
  %11 = mul nuw nsw i64 %indvars.iv25, 769
  %arrayidx19 = getelementptr inbounds nuw [2048 x i8], ptr @_ZN12_GLOBAL__N_16plateAE, i64 %indvars.iv25
  br label %for.body15

for.body15:                                       ; preds = %for.cond12.preheader, %for.body15
  %indvars.iv = phi i64 [ 1, %for.cond12.preheader ], [ %indvars.iv.next, %for.body15 ]
  %12 = mul nuw nsw i64 %indvars.iv, 193
  %13 = add nuw nsw i64 %12, %11
  %xor38 = xor i64 %indvars.iv, %indvars.iv25
  %xor = trunc i64 %xor38 to i32
  %mul17 = mul nuw nsw i32 %xor, 31
  %14 = trunc nuw nsw i64 %13 to i32
  %add18 = add nuw nsw i32 %mul17, %14
  %and = and i32 %add18, 65535
  %arrayidx21 = getelementptr inbounds nuw [4 x i8], ptr %arrayidx19, i64 %indvars.iv
  store i32 %and, ptr %arrayidx21, align 4, !tbaa !16
  %indvars.iv.next = add nuw nsw i64 %indvars.iv, 1
  %exitcond.not = icmp eq i64 %indvars.iv.next, 511
  br i1 %exitcond.not, label %for.inc22, label %for.body15, !llvm.loop !17

for.inc22:                                        ; preds = %for.body15
  %indvars.iv.next26 = add nuw nsw i64 %indvars.iv25, 1
  %exitcond28.not = icmp eq i64 %indvars.iv.next26, 511
  br i1 %exitcond28.not, label %for.cond1.preheader.lr.ph.i, label %for.cond12.preheader, !llvm.loop !19

for.cond1.preheader.lr.ph.i:                      ; preds = %for.inc22
  %sub.i = sub i32 16, %cond7
  %mul.i = mul i32 %sub.i, %cond7
  %mul9.i = shl i32 %cond7, 1
  %add.i = add i32 %mul9.i, 16
  %add10.i = add i32 %mul.i, %add.i
  %mul11.i = shl i32 %add10.i, 1
  %sub12.i = sub i32 256, %mul11.i
  br label %for.cond1.preheader.i

for.cond1.preheader.i:                            ; preds = %for.end49.i, %for.cond1.preheader.lr.ph.i
  %t.010.i = phi i32 [ 0, %for.cond1.preheader.lr.ph.i ], [ %inc51.i, %for.end49.i ]
  %next.addr.09.i = phi ptr [ @_ZN12_GLOBAL__N_16plateBE, %for.cond1.preheader.lr.ph.i ], [ %current.addr.08.i, %for.end49.i ]
  %current.addr.08.i = phi ptr [ @_ZN12_GLOBAL__N_16plateAE, %for.cond1.preheader.lr.ph.i ], [ %next.addr.09.i, %for.end49.i ]
  br label %for.cond5.preheader.i

for.cond5.preheader.i:                            ; preds = %for.inc47.i, %for.cond1.preheader.i
  %indvars.iv12.i = phi i64 [ 1, %for.cond1.preheader.i ], [ %indvars.iv.next13.i, %for.inc47.i ]
  %arrayidx.i = getelementptr inbounds nuw [2048 x i8], ptr %current.addr.08.i, i64 %indvars.iv12.i
  %arrayidx24.i = getelementptr i8, ptr %arrayidx.i, i64 -2048
  %arrayidx29.i = getelementptr inbounds nuw i8, ptr %arrayidx.i, i64 2048
  %arrayidx44.i = getelementptr inbounds nuw [2048 x i8], ptr %next.addr.09.i, i64 %indvars.iv12.i
  %.pre.i = load i32, ptr %arrayidx.i, align 64, !tbaa !16
  %arrayidx36.phi.trans.insert.i = getelementptr inbounds nuw i8, ptr %arrayidx.i, i64 4
  %.pre17.i = load i32, ptr %arrayidx36.phi.trans.insert.i, align 4, !tbaa !16
  br label %for.body8.i

for.body8.i:                                      ; preds = %for.body8.i, %for.cond5.preheader.i
  %15 = phi i32 [ %.pre17.i, %for.cond5.preheader.i ], [ %17, %for.body8.i ]
  %16 = phi i32 [ %.pre.i, %for.cond5.preheader.i ], [ %15, %for.body8.i ]
  %indvars.iv.i = phi i64 [ 1, %for.cond5.preheader.i ], [ %indvars.iv.next.i, %for.body8.i ]
  %indvars.iv.next.i = add nuw nsw i64 %indvars.iv.i, 1
  %arrayidx20.i = getelementptr inbounds nuw [4 x i8], ptr %arrayidx.i, i64 %indvars.iv.next.i
  %17 = load i32, ptr %arrayidx20.i, align 4, !tbaa !16
  %add21.i = add i32 %17, %16
  %arrayidx26.i = getelementptr inbounds nuw [4 x i8], ptr %arrayidx24.i, i64 %indvars.iv.i
  %18 = load i32, ptr %arrayidx26.i, align 4, !tbaa !16
  %arrayidx31.i = getelementptr inbounds nuw [4 x i8], ptr %arrayidx29.i, i64 %indvars.iv.i
  %19 = load i32, ptr %arrayidx31.i, align 4, !tbaa !16
  %add32.i = add i32 %19, %18
  %mul37.i = mul i32 %15, %sub12.i
  %mul38.i = mul i32 %add21.i, %mul.i
  %mul40.i = mul i32 %add32.i, %add.i
  %add39.i = add i32 %mul37.i, 128
  %add41.i = add i32 %add39.i, %mul38.i
  %add42.i = add i32 %add41.i, %mul40.i
  %shr.i = lshr i32 %add42.i, 8
  %arrayidx46.i = getelementptr inbounds nuw [4 x i8], ptr %arrayidx44.i, i64 %indvars.iv.i
  store i32 %shr.i, ptr %arrayidx46.i, align 4, !tbaa !16
  %exitcond.not.i = icmp eq i64 %indvars.iv.next.i, 511
  br i1 %exitcond.not.i, label %for.inc47.i, label %for.body8.i, !llvm.loop !20

for.inc47.i:                                      ; preds = %for.body8.i
  %indvars.iv.next13.i = add nuw nsw i64 %indvars.iv12.i, 1
  %exitcond15.not.i = icmp eq i64 %indvars.iv.next13.i, 511
  br i1 %exitcond15.not.i, label %for.end49.i, label %for.cond5.preheader.i, !llvm.loop !21

for.end49.i:                                      ; preds = %for.inc47.i
  %inc51.i = add nuw i32 %t.010.i, 1
  %exitcond16.not.i = icmp eq i32 %inc51.i, %cond14
  br i1 %exitcond16.not.i, label %for.cond32.preheader, label %for.cond1.preheader.i, !llvm.loop !22

for.cond32.preheader:                             ; preds = %for.end49.i, %for.inc56
  %indvars.iv33 = phi i64 [ %indvars.iv.next34, %for.inc56 ], [ 0, %for.end49.i ]
  %weighted.021 = phi i64 [ %add52, %for.inc56 ], [ 0, %for.end49.i ]
  %total.020 = phi i64 [ %add40, %for.inc56 ], [ 0, %for.end49.i ]
  %arrayidx37 = getelementptr inbounds nuw [2048 x i8], ptr %next.addr.09.i, i64 %indvars.iv33
  %20 = shl nuw nsw i64 %indvars.iv33, 9
  %21 = or disjoint i64 %20, 1
  br label %for.body35

for.body35:                                       ; preds = %for.cond32.preheader, %for.body35
  %indvars.iv29 = phi i64 [ 0, %for.cond32.preheader ], [ %indvars.iv.next30, %for.body35 ]
  %weighted.118 = phi i64 [ %weighted.021, %for.cond32.preheader ], [ %add52, %for.body35 ]
  %total.117 = phi i64 [ %total.020, %for.cond32.preheader ], [ %add40, %for.body35 ]
  %arrayidx39 = getelementptr inbounds nuw [4 x i8], ptr %arrayidx37, i64 %indvars.iv29
  %22 = load i32, ptr %arrayidx39, align 4, !tbaa !16
  %conv = zext i32 %22 to i64
  %add40 = add i64 %total.117, %conv
  %23 = add nuw nsw i64 %21, %indvars.iv29
  %mul51 = mul nuw nsw i64 %23, %conv
  %add52 = add i64 %mul51, %weighted.118
  %indvars.iv.next30 = add nuw nsw i64 %indvars.iv29, 1
  %exitcond32.not = icmp eq i64 %indvars.iv.next30, 512
  br i1 %exitcond32.not, label %for.inc56, label %for.body35, !llvm.loop !23

for.inc56:                                        ; preds = %for.body35
  %indvars.iv.next34 = add nuw nsw i64 %indvars.iv33, 1
  %exitcond36.not = icmp eq i64 %indvars.iv.next34, 512
  br i1 %exitcond36.not, label %for.end58, label %for.cond32.preheader, !llvm.loop !24

for.end58:                                        ; preds = %for.inc56
  %arrayidx60 = getelementptr inbounds nuw i8, ptr %next.addr.09.i, i64 525312
  %24 = load i32, ptr %arrayidx60, align 4, !tbaa !16
  %call61 = tail call i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @.str, i64 noundef %add40, i64 noundef %add52, i32 noundef %24)
  br label %cleanup.cont

cleanup.cont:                                     ; preds = %for.end58, %cond.end6
  %retval.0 = phi i32 [ 0, %for.end58 ], [ 2, %cond.end6 ]
  ret i32 %retval.0
}

; Function Attrs: mustprogress nocallback nofree nosync nounwind willreturn memory(argmem: readwrite)
declare void @llvm.lifetime.start.p0(ptr captures(none)) #1

; Function Attrs: mustprogress nocallback nofree nosync nounwind willreturn memory(argmem: readwrite)
declare void @llvm.lifetime.end.p0(ptr captures(none)) #1

; Function Attrs: nofree nounwind
declare dso_local noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #2

; Function Attrs: mustprogress nocallback nofree nounwind willreturn
declare dso_local i32 @strtoul(ptr noundef readonly, ptr noundef captures(none), i32 noundef) local_unnamed_addr #3

attributes #0 = { mustprogress nofree norecurse nounwind uwtable "min-legal-vector-width"="0" "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cmov,+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #1 = { mustprogress nocallback nofree nosync nounwind willreturn memory(argmem: readwrite) }
attributes #2 = { nofree nounwind "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cmov,+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #3 = { mustprogress nocallback nofree nounwind willreturn "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cmov,+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #4 = { nounwind }

!llvm.dbg.cu = !{!0}
!llvm.module.flags = !{!2, !3, !4, !5}
!llvm.ident = !{!6}
!llvm.errno.tbaa = !{!7}

!0 = distinct !DICompileUnit(language: DW_LANG_C_plus_plus_14, file: !1, producer: "clang version 23.1.8 (https://github.com/msys2/MINGW-packages 76c1cbab809b8c8bc3e32456db51b6da69fe1d60)", isOptimized: true, runtimeVersion: 0, emissionKind: NoDebug, splitDebugInlining: false, nameTableKind: None)
!1 = !DIFile(filename: ".\\benchmarks/diffusion.cpp", directory: ".")
!2 = !{i32 2, !"Debug Info Version", i32 3}
!3 = !{i32 8, !"PIC Level", i32 2}
!4 = !{i32 7, !"uwtable", i32 2}
!5 = !{i32 1, !"MaxTLSAlign", i32 65536}
!6 = !{!"clang version 23.1.8 (https://github.com/msys2/MINGW-packages 76c1cbab809b8c8bc3e32456db51b6da69fe1d60)"}
!7 = !{!8, !9, i64 0}
!8 = !{!"__libc_errno", !9, i64 0}
!9 = !{!"int", !10, i64 0}
!10 = !{!"omnipotent char", !11, i64 0}
!11 = !{!"Simple C++ TBAA"}
!12 = !{!13, !13, i64 0}
!13 = !{!"p1 omnipotent char", !14, i64 0}
!14 = !{!"any pointer", !10, i64 0}
!15 = !{!10, !10, i64 0}
!16 = !{!9, !9, i64 0}
!17 = distinct !{!17, !18}
!18 = !{!"llvm.loop.mustprogress"}
!19 = distinct !{!19, !18}
!20 = distinct !{!20, !18}
!21 = distinct !{!21, !18}
!22 = distinct !{!22, !18}
!23 = distinct !{!23, !18}
!24 = distinct !{!24, !18}
