; ModuleID = 'benchmarks/diffusion.cpp'
source_filename = "benchmarks/diffusion.cpp"
target datalayout = "e-m:w-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-f80:128-n8:16:32:64-S128"
target triple = "x86_64-w64-windows-gnu"

@_ZN12_GLOBAL__N_16plateAE = internal unnamed_addr global [512 x [512 x i32]] zeroinitializer, align 64
@_ZN12_GLOBAL__N_16plateBE = internal unnamed_addr global [512 x [512 x i32]] zeroinitializer, align 64
@.str = private unnamed_addr constant [36 x i8] c"total=%llu weighted=%llu center=%u\0A\00", align 1

; Function Attrs: mustprogress nofree norecurse nounwind uwtable
define dso_local noundef range(i32 0, 3) i32 @main(i32 noundef %0, ptr nofree noundef readonly captures(none) %1) local_unnamed_addr #0 {
  %3 = alloca ptr, align 8
  %4 = alloca ptr, align 8
  %5 = icmp sgt i32 %0, 1
  br i1 %5, label %6, label %37

6:                                                ; preds = %2
  %7 = getelementptr inbounds nuw i8, ptr %1, i64 8
  %8 = load ptr, ptr %7, align 8, !tbaa !12
  call void @llvm.lifetime.start.p0(ptr nonnull %4) #5
  store ptr null, ptr %4, align 8, !tbaa !12
  %9 = call i32 @strtoul(ptr noundef %8, ptr noundef nonnull %4, i32 noundef 10)
  %10 = load ptr, ptr %4, align 8, !tbaa !12
  %11 = icmp eq ptr %10, %8
  br i1 %11, label %19, label %12

12:                                               ; preds = %6
  %13 = load i8, ptr %10, align 1, !tbaa !15
  %14 = icmp ne i8 %13, 0
  %15 = add i32 %9, -10001
  %16 = icmp ult i32 %15, -10000
  %17 = select i1 %14, i1 true, i1 %16
  %18 = select i1 %17, i32 0, i32 %9
  br label %19

19:                                               ; preds = %12, %6
  %20 = phi i32 [ 0, %6 ], [ %18, %12 ]
  call void @llvm.lifetime.end.p0(ptr nonnull %4) #5
  %21 = icmp eq i32 %0, 2
  br i1 %21, label %37, label %22

22:                                               ; preds = %19
  %23 = getelementptr inbounds nuw i8, ptr %1, i64 16
  %24 = load ptr, ptr %23, align 8, !tbaa !12
  call void @llvm.lifetime.start.p0(ptr nonnull %3) #5
  store ptr null, ptr %3, align 8, !tbaa !12
  %25 = call i32 @strtoul(ptr noundef %24, ptr noundef nonnull %3, i32 noundef 10)
  %26 = load ptr, ptr %3, align 8, !tbaa !12
  %27 = icmp eq ptr %26, %24
  br i1 %27, label %35, label %28

28:                                               ; preds = %22
  %29 = load i8, ptr %26, align 1, !tbaa !15
  %30 = icmp ne i8 %29, 0
  %31 = add i32 %25, -16
  %32 = icmp ult i32 %31, -15
  %33 = select i1 %30, i1 true, i1 %32
  %34 = select i1 %33, i32 0, i32 %25
  br label %35

35:                                               ; preds = %22, %28
  %36 = phi i32 [ 0, %22 ], [ %34, %28 ]
  call void @llvm.lifetime.end.p0(ptr nonnull %3) #5
  br label %37

37:                                               ; preds = %2, %19, %35
  %38 = phi i32 [ %20, %35 ], [ %20, %19 ], [ 512, %2 ]
  %39 = phi i32 [ %36, %35 ], [ 7, %19 ], [ 7, %2 ]
  %40 = icmp eq i32 %38, 0
  %41 = icmp eq i32 %39, 0
  %42 = icmp sgt i32 %0, 3
  %43 = or i1 %42, %41
  %44 = or i1 %40, %43
  br i1 %44, label %230, label %45

45:                                               ; preds = %37, %164
  %46 = phi i64 [ %181, %164 ], [ 1, %37 ]
  %47 = mul nuw nsw i64 %46, 769
  %48 = getelementptr inbounds nuw [2048 x i8], ptr @_ZN12_GLOBAL__N_16plateAE, i64 %46
  %49 = insertelement <4 x i64> poison, i64 %46, i64 0
  %50 = shufflevector <4 x i64> %49, <4 x i64> poison, <4 x i32> zeroinitializer
  %51 = insertelement <4 x i64> poison, i64 %47, i64 0
  %52 = shufflevector <4 x i64> %51, <4 x i64> poison, <4 x i32> zeroinitializer
  br label %53

53:                                               ; preds = %53, %45
  %54 = phi i64 [ 0, %45 ], [ %66, %53 ]
  %55 = phi <4 x i64> [ <i64 1, i64 2, i64 3, i64 4>, %45 ], [ %67, %53 ]
  %56 = mul nuw nsw <4 x i64> %55, splat (i64 193)
  %57 = add nuw nsw <4 x i64> %56, %52
  %58 = xor <4 x i64> %55, %50
  %59 = trunc <4 x i64> %58 to <4 x i32>
  %60 = mul nuw nsw <4 x i32> %59, splat (i32 31)
  %61 = trunc nuw nsw <4 x i64> %57 to <4 x i32>
  %62 = add nuw nsw <4 x i32> %60, %61
  %63 = and <4 x i32> %62, splat (i32 65535)
  %64 = getelementptr inbounds nuw [4 x i8], ptr %48, i64 %54
  %65 = getelementptr inbounds nuw i8, ptr %64, i64 4
  store <4 x i32> %63, ptr %65, align 4, !tbaa !16
  %66 = add nuw i64 %54, 4
  %67 = add nuw nsw <4 x i64> %55, splat (i64 4)
  %68 = icmp eq i64 %66, 508
  br i1 %68, label %164, label %53, !llvm.loop !17

69:                                               ; preds = %164
  %70 = sub nsw i32 16, %39
  %71 = mul nsw i32 %70, %39
  %72 = shl nuw nsw i32 %39, 1
  %73 = add nuw nsw i32 %72, 16
  %74 = add nsw i32 %71, %73
  %75 = shl nsw i32 %74, 1
  %76 = sub nsw i32 256, %75
  %77 = insertelement <4 x i32> poison, i32 %76, i64 0
  %78 = shufflevector <4 x i32> %77, <4 x i32> poison, <4 x i32> zeroinitializer
  %79 = insertelement <4 x i32> poison, i32 %71, i64 0
  %80 = shufflevector <4 x i32> %79, <4 x i32> poison, <4 x i32> zeroinitializer
  %81 = insertelement <4 x i32> poison, i32 %73, i64 0
  %82 = shufflevector <4 x i32> %81, <4 x i32> poison, <4 x i32> zeroinitializer
  br label %83

83:                                               ; preds = %124, %69
  %84 = phi i32 [ 0, %69 ], [ %125, %124 ]
  %85 = phi ptr [ @_ZN12_GLOBAL__N_16plateBE, %69 ], [ %86, %124 ]
  %86 = phi ptr [ @_ZN12_GLOBAL__N_16plateAE, %69 ], [ %85, %124 ]
  br label %87

87:                                               ; preds = %127, %83
  %88 = phi i64 [ 1, %83 ], [ %162, %127 ]
  %89 = getelementptr inbounds nuw [2048 x i8], ptr %86, i64 %88
  %90 = getelementptr i8, ptr %89, i64 -2048
  %91 = getelementptr inbounds nuw i8, ptr %89, i64 2048
  %92 = getelementptr inbounds nuw [2048 x i8], ptr %85, i64 %88
  %93 = load i32, ptr %89, align 64, !tbaa !16
  %94 = getelementptr inbounds nuw i8, ptr %89, i64 4
  %95 = load i32, ptr %94, align 4, !tbaa !16
  %96 = insertelement <4 x i32> poison, i32 %95, i64 3
  %97 = insertelement <4 x i32> poison, i32 %93, i64 3
  br label %98

98:                                               ; preds = %98, %87
  %99 = phi i64 [ 0, %87 ], [ %122, %98 ]
  %100 = phi <4 x i32> [ %96, %87 ], [ %105, %98 ]
  %101 = phi <4 x i32> [ %97, %87 ], [ %106, %98 ]
  %102 = or disjoint i64 %99, 1
  %103 = getelementptr inbounds nuw [4 x i8], ptr %89, i64 %99
  %104 = getelementptr inbounds nuw i8, ptr %103, i64 8
  %105 = load <4 x i32>, ptr %104, align 8, !tbaa !16
  %106 = shufflevector <4 x i32> %100, <4 x i32> %105, <4 x i32> <i32 3, i32 4, i32 5, i32 6>
  %107 = shufflevector <4 x i32> %101, <4 x i32> %106, <4 x i32> <i32 3, i32 4, i32 5, i32 6>
  %108 = add <4 x i32> %105, %107
  %109 = getelementptr inbounds nuw [4 x i8], ptr %90, i64 %102
  %110 = load <4 x i32>, ptr %109, align 4, !tbaa !16
  %111 = getelementptr inbounds nuw [4 x i8], ptr %91, i64 %102
  %112 = load <4 x i32>, ptr %111, align 4, !tbaa !16
  %113 = add <4 x i32> %112, %110
  %114 = mul <4 x i32> %106, %78
  %115 = mul <4 x i32> %108, %80
  %116 = mul <4 x i32> %113, %82
  %117 = add <4 x i32> %114, splat (i32 128)
  %118 = add <4 x i32> %117, %115
  %119 = add <4 x i32> %118, %116
  %120 = lshr <4 x i32> %119, splat (i32 8)
  %121 = getelementptr inbounds nuw [4 x i8], ptr %92, i64 %102
  store <4 x i32> %120, ptr %121, align 4, !tbaa !16
  %122 = add nuw i64 %99, 4
  %123 = icmp eq i64 %122, 508
  br i1 %123, label %127, label %98, !llvm.loop !21

124:                                              ; preds = %127
  %125 = add nuw nsw i32 %84, 1
  %126 = icmp eq i32 %125, %38
  br i1 %126, label %183, label %83, !llvm.loop !22

127:                                              ; preds = %98
  %128 = extractelement <4 x i32> %105, i64 2
  %129 = extractelement <4 x i32> %105, i64 3
  %130 = getelementptr inbounds nuw i8, ptr %89, i64 2040
  %131 = load i32, ptr %130, align 8, !tbaa !16
  %132 = add i32 %131, %128
  %133 = getelementptr i8, ptr %89, i64 -12
  %134 = load i32, ptr %133, align 4, !tbaa !16
  %135 = getelementptr inbounds nuw i8, ptr %89, i64 4084
  %136 = load i32, ptr %135, align 4, !tbaa !16
  %137 = add i32 %136, %134
  %138 = mul i32 %129, %76
  %139 = mul i32 %132, %71
  %140 = mul i32 %137, %73
  %141 = add i32 %138, 128
  %142 = add i32 %141, %139
  %143 = add i32 %142, %140
  %144 = lshr i32 %143, 8
  %145 = getelementptr inbounds nuw i8, ptr %92, i64 2036
  store i32 %144, ptr %145, align 4, !tbaa !16
  %146 = getelementptr inbounds nuw i8, ptr %89, i64 2044
  %147 = load i32, ptr %146, align 4, !tbaa !16
  %148 = add i32 %147, %129
  %149 = getelementptr i8, ptr %89, i64 -8
  %150 = load i32, ptr %149, align 8, !tbaa !16
  %151 = getelementptr inbounds nuw i8, ptr %89, i64 4088
  %152 = load i32, ptr %151, align 8, !tbaa !16
  %153 = add i32 %152, %150
  %154 = mul i32 %131, %76
  %155 = mul i32 %148, %71
  %156 = mul i32 %153, %73
  %157 = add i32 %154, 128
  %158 = add i32 %157, %155
  %159 = add i32 %158, %156
  %160 = lshr i32 %159, 8
  %161 = getelementptr inbounds nuw i8, ptr %92, i64 2040
  store i32 %160, ptr %161, align 8, !tbaa !16
  %162 = add nuw nsw i64 %88, 1
  %163 = icmp eq i64 %162, 511
  br i1 %163, label %124, label %87, !llvm.loop !23

164:                                              ; preds = %53
  %165 = trunc i64 %46 to i32
  %166 = xor i32 %165, 509
  %167 = mul nuw nsw i32 %166, 31
  %168 = trunc i64 %47 to i32
  %169 = add i32 %168, 32701
  %170 = add i32 %167, %169
  %171 = and i32 %170, 65535
  %172 = getelementptr inbounds nuw i8, ptr %48, i64 2036
  store i32 %171, ptr %172, align 4, !tbaa !16
  %173 = trunc i64 %46 to i32
  %174 = xor i32 %173, 510
  %175 = mul nuw nsw i32 %174, 31
  %176 = trunc i64 %47 to i32
  %177 = add i32 %176, 32894
  %178 = add i32 %175, %177
  %179 = and i32 %178, 65535
  %180 = getelementptr inbounds nuw i8, ptr %48, i64 2040
  store i32 %179, ptr %180, align 8, !tbaa !16
  %181 = add nuw nsw i64 %46, 1
  %182 = icmp eq i64 %181, 511
  br i1 %182, label %69, label %45, !llvm.loop !24

183:                                              ; preds = %124, %223
  %184 = phi i64 [ %228, %223 ], [ 0, %124 ]
  %185 = phi i64 [ %227, %223 ], [ 0, %124 ]
  %186 = phi i64 [ %225, %223 ], [ 0, %124 ]
  %187 = getelementptr inbounds nuw [2048 x i8], ptr %85, i64 %184
  %188 = shl nuw nsw i64 %184, 9
  %189 = or disjoint i64 %188, 1
  %190 = insertelement <2 x i64> <i64 poison, i64 0>, i64 %185, i64 0
  %191 = insertelement <2 x i64> <i64 poison, i64 0>, i64 %186, i64 0
  %192 = insertelement <2 x i64> poison, i64 %189, i64 0
  %193 = shufflevector <2 x i64> %192, <2 x i64> poison, <2 x i32> zeroinitializer
  %194 = add nuw <2 x i64> splat (i64 2), %193
  br label %195

195:                                              ; preds = %195, %183
  %196 = phi i64 [ 0, %183 ], [ %216, %195 ]
  %197 = phi <2 x i64> [ <i64 0, i64 1>, %183 ], [ %217, %195 ]
  %198 = phi <2 x i64> [ %190, %183 ], [ %214, %195 ]
  %199 = phi <2 x i64> [ zeroinitializer, %183 ], [ %215, %195 ]
  %200 = phi <2 x i64> [ %191, %183 ], [ %208, %195 ]
  %201 = phi <2 x i64> [ zeroinitializer, %183 ], [ %209, %195 ]
  %202 = getelementptr inbounds nuw [4 x i8], ptr %187, i64 %196
  %203 = getelementptr inbounds nuw i8, ptr %202, i64 8
  %204 = load <2 x i32>, ptr %202, align 4, !tbaa !16
  %205 = load <2 x i32>, ptr %203, align 4, !tbaa !16
  %206 = zext <2 x i32> %204 to <2 x i64>
  %207 = zext <2 x i32> %205 to <2 x i64>
  %208 = add <2 x i64> %200, %206
  %209 = add <2 x i64> %201, %207
  %210 = add nuw nsw <2 x i64> %193, %197
  %211 = add nuw <2 x i64> %197, %194
  %212 = mul nuw nsw <2 x i64> %210, %206
  %213 = mul nuw nsw <2 x i64> %211, %207
  %214 = add <2 x i64> %212, %198
  %215 = add <2 x i64> %213, %199
  %216 = add nuw i64 %196, 4
  %217 = add nuw <2 x i64> %197, splat (i64 4)
  %218 = icmp eq i64 %216, 512
  br i1 %218, label %223, label %195, !llvm.loop !25

219:                                              ; preds = %223
  %220 = getelementptr inbounds nuw i8, ptr %85, i64 525312
  %221 = load i32, ptr %220, align 4, !tbaa !16
  %222 = tail call i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @.str, i64 noundef %225, i64 noundef %227, i32 noundef %221)
  br label %230

223:                                              ; preds = %195
  %224 = add <2 x i64> %209, %208
  %225 = tail call i64 @llvm.vector.reduce.add.v2i64(<2 x i64> %224)
  %226 = add <2 x i64> %215, %214
  %227 = tail call i64 @llvm.vector.reduce.add.v2i64(<2 x i64> %226)
  %228 = add nuw nsw i64 %184, 1
  %229 = icmp eq i64 %228, 512
  br i1 %229, label %219, label %183, !llvm.loop !26

230:                                              ; preds = %37, %219
  %231 = phi i32 [ 0, %219 ], [ 2, %37 ]
  ret i32 %231
}

; Function Attrs: mustprogress nocallback nofree nosync nounwind willreturn memory(argmem: readwrite)
declare void @llvm.lifetime.start.p0(ptr captures(none)) #1

; Function Attrs: mustprogress nocallback nofree nosync nounwind willreturn memory(argmem: readwrite)
declare void @llvm.lifetime.end.p0(ptr captures(none)) #1

; Function Attrs: nofree nounwind
declare dso_local noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #2

; Function Attrs: mustprogress nocallback nofree nounwind willreturn
declare dso_local i32 @strtoul(ptr noundef readonly, ptr noundef captures(none), i32 noundef) local_unnamed_addr #3

; Function Attrs: nocallback nocreateundeforpoison nofree nosync nounwind speculatable willreturn memory(none)
declare i64 @llvm.vector.reduce.add.v2i64(<2 x i64>) #4

attributes #0 = { mustprogress nofree norecurse nounwind uwtable "min-legal-vector-width"="0" "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cmov,+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #1 = { mustprogress nocallback nofree nosync nounwind willreturn memory(argmem: readwrite) }
attributes #2 = { nofree nounwind "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cmov,+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #3 = { mustprogress nocallback nofree nounwind willreturn "no-trapping-math"="true" "stack-protector-buffer-size"="8" "target-cpu"="x86-64" "target-features"="+cmov,+cx8,+fxsr,+mmx,+sse,+sse2,+x87" "tune-cpu"="generic" }
attributes #4 = { nocallback nocreateundeforpoison nofree nosync nounwind speculatable willreturn memory(none) }
attributes #5 = { nounwind }

!llvm.dbg.cu = !{!0}
!llvm.module.flags = !{!2, !3, !4, !5}
!llvm.ident = !{!6}
!llvm.errno.tbaa = !{!7}

!0 = distinct !DICompileUnit(language: DW_LANG_C_plus_plus_14, file: !1, producer: "clang version 23.1.8 (https://github.com/msys2/MINGW-packages 76c1cbab809b8c8bc3e32456db51b6da69fe1d60)", isOptimized: true, runtimeVersion: 0, emissionKind: NoDebug, splitDebugInlining: false, nameTableKind: None)
!1 = !DIFile(filename: "benchmarks/diffusion.cpp", directory: ".")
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
!17 = distinct !{!17, !18, !19, !20}
!18 = !{!"llvm.loop.mustprogress"}
!19 = !{!"llvm.loop.isvectorized", i32 1}
!20 = !{!"llvm.loop.unroll.runtime.disable"}
!21 = distinct !{!21, !18, !19, !20}
!22 = distinct !{!22, !18}
!23 = distinct !{!23, !18}
!24 = distinct !{!24, !18}
!25 = distinct !{!25, !18, !19, !20}
!26 = distinct !{!26, !18}
