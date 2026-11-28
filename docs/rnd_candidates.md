# 빌려 쓸 수 있는 코드·아이디어 조사 (2026-11-25)

목적: 남은 1~2주 안에 `scripts/postprocess.py`에 **실제로 가져다 쓸 수 있는** 공개 코드·상용 도구의 아이디어를 찾고,
각각을 "한 단계만 바꾼 before → after 한 줄"로 평가할 방법까지 정한다.
`docs/mocap_survey.md`에서 이미 다룬 것(RGB MoCap, FreeMoCap, Pose2Sim 구조, WHAM, GVHMR, TRAM, PhysCap)은 반복하지 않고,
그 안에서 **파일·함수 단위로 새로 확인한 내용**만 적는다.

## 0. 결론 먼저

| 순위 | 할 일 | 빌려 오는 것 | 시간 | ablation 표에 추가될 줄 / 지표 |
|---|---|---|---|---|
| 1 | 논문에서 쓰는 지표 추가 | WHAM `compute_jitter`·`compute_foot_sliding`, GMD `calculate_skating_ratio`, Procrustes 정렬 | 1~2h | 새 열: jerk 떨림, 미끄러짐 비율, PA-MPJPE, 가속도 오차 |
| 2 | MediaPipe 내부 스무딩 끄고 켜기 | 코드 없음 (`smooth_landmarks=False`로 한 번 더 추출) | 1h (실제 영상 필요) | "A0 raw(내부 필터 꺼짐)" 줄. 떨림, 점프 높이 vs 물리식 |
| 3 | 필터 종류 비교 (Butterworth ↔ One Euro 양방향) | Pose2Sim `one_euro_filter_1d` (약 30줄) 또는 jaantollander 구현 (45줄) | 2~3h | A3 줄을 필터만 바꿔 2~3개. 떨림, joint_err, 점프 최고 높이 |
| 4 | 공중 구간을 포물선으로 맞추기 + 실제 키로 축척 보정 | Rokoko Locomotion 필터의 "jumping arc" 아이디어 (코드 아님, 직접 20줄) | 2h | A8 다음 줄. hip_rmse_flight, jump_cm |
| 5 (조건부) | 카메라 움직임 보정 | BoT-SORT `tracker/gmc.py`의 sparse optical flow 경로 (MIT, 약 60줄) | 4~6h | 손으로 든 영상에서만. 점프 높이 오차, 접촉 판정 정확도 |

- 4장 제한이라 본문에 넣을 수 있는 건 1~2줄이다. 나머지는 README나 부록 표로 보낸다.
- 1번은 영상 없이 지금 바로 할 수 있고, 2번은 실제 영상이 있어야만 가능하다 (가짜 데이터에는 MediaPipe 내부 필터가 없다).
- Unity 보너스는 새 리타깃 코드를 빌리지 말고 **교수님 Unity 프로젝트에 `_ours.csv`를 그대로 넣는 길**이 가장 싸다 (아래 D절).

## 1. 확인 방법과 한계

- GitHub 저장소는 `raw.githubusercontent.com`에서 **소스 파일과 LICENSE 파일을 직접 내려받아** 읽었다. 아래 "확인함"은 그 파일을 실제로 본 것이다.
- GitHub API와 저장소 웹 페이지는 이 환경에서 막혀 있었다. 그래서 **별(star) 수, 마지막 커밋 날짜, 보관(archived) 여부는 확인하지 못했고** 이 문서에 적지 않았다.
- PyPI 메타데이터(버전, 의존성)는 `pypi.org/pypi/<이름>/json`으로 확인했다.
- 어떤 후보도 실행해 보지 않았다. 줄 수와 함수 이름은 파일을 읽어 센 것이고, "효과가 있을 것"은 전부 예상이다.
- 가짜 데이터(`synthetic.py`)는 정사영 고정 카메라(1m = 400px)이고 visibility가 항상 0.99다. 그래서 2번(내부 스무딩), 5번(카메라 움직임), visibility 가중 필터는 **지금 가짜 데이터로는 검증할 수 없다.** 가짜 데이터를 늘리거나 실제 영상이 필요하다.

## 2. 후보별 정리

문제 번호(P1~P9)는 docs/project_notes.md 기준.

### A. 떨림 제거 (P4)

#### A1. MediaPipe 내부 스무딩 끄고 켜기 — 코드 0줄, 가장 먼저 확인할 것
- 출처: `google-ai-edge/mediapipe`, `mediapipe/modules/pose_landmark/pose_landmark_filtering.pbtxt` (Apache-2.0, 확인함)
- 확인한 사실: 레거시 `mp.solutions.pose`에서 `smooth_landmarks=True`면 **MediaPipe가 이미 One Euro 필터를 건다.**
  - 2D 좌표: `min_cutoff 0.05, beta 80, derivate_cutoff 1.0` (사람 크기에 따라 값 스케일 조정)
  - world 좌표: `min_cutoff 0.1, beta 40, derivate_cutoff 1.0, disable_value_scaling: true`
  - visibility도 따로 저역통과 필터를 거친다.
- 우리와의 관계: `extract.py`는 제공 코드와 같게 `smooth_landmarks=True`다. 즉 우리가 "raw"라고 부르는 건 **이미 한 번 걸러진 값**이고, 그 필터는 한 방향(causal)이라 지연이 생긴다. 2D와 world의 설정이 달라 **둘의 지연이 서로 다를 수 있다.** 우리 높이 복원은 2D와 3D를 같은 프레임끼리 비교하므로(`height()`의 bias) 영향을 받을 가능성이 있다. 이건 **가설이고 재 보지 않았다.**
- 빌릴 것: 없음. `extract.py`에 `--no-mp-smooth` 옵션 하나(3줄)만 추가.
- Mac: 문제 없음 (지금 쓰는 0.10.21 그대로).
- 시간: 1h (추출 한 번 더 + 표 한 줄).
- 한 줄 실험: 같은 영상을 `smooth_landmarks=False/True`로 추출 → (a) raw 떨림(jitter_ms2), (b) 우리 파이프라인을 똑같이 돌린 뒤 점프 높이와 물리식 g·T²/8의 차이, (c) 2D 엉덩이 최고점 프레임과 3D 발 최저점 프레임의 시간 차.
- 위험: 필수 항목(raw vs 제공 코드)은 **제공 코드와 같은 설정(True)** 으로 유지해야 한다. False는 보너스 줄로만 쓴다. 끄면 Hampel이 잡아야 할 튀는 값이 늘 수 있다.

#### A2. One Euro 필터 참조 구현
| 구현 | URL | 라이선스 | 크기 | 메모 |
|---|---|---|---|---|
| Casiez 공식 | https://github.com/casiez/OneEuroFilter (`python/OneEuroFilter/OneEuroFilter.py`) | BSD-3-Clause (파일 머리말과 `pyproject.toml` 분류자로 확인. 저장소 루트의 LICENSE 파일은 찾지 못함) | 222줄, 순수 파이썬 | PyPI `OneEuroFilter` 0.2.1 (2024-08). 의존성 없음 |
| Jaan Tollander | https://github.com/jaantollander/OneEuroFilter (`python/one_euro_filter.py`) | MIT (확인함) | **45줄** | `math`만 사용. 스칼라 하나씩 처리 |
| Pose2Sim | https://github.com/perfanalytics/pose2sim (`Pose2Sim/filtering.py`의 `one_euro_filter_1d`) | BSD-3-Clause (확인함) | 약 75줄 (핵심 루프 30줄) | **앞→뒤, 뒤→앞 두 번 적용해 지연을 없앤 버전.** 기본값 `min_cutoff 2.5, beta 0.9, d_cutoff 1.0` |
- 빌릴 것: Pose2Sim 방식의 **양방향 One Euro**. 핵심 루프는 numpy만 쓰므로 scipy 없이 그대로 옮길 수 있다 (파일 자체는 맨 위에서 scipy·statsmodels·filterpy를 import하므로 **파일을 통째로 import하면 안 되고 함수만 옮겨야 한다**).
- 왜 후보인가: Butterworth는 cutoff가 고정이라 "가만히 있을 때 떨림"과 "점프처럼 빠른 동작"을 같은 세기로 거른다. One Euro는 속도가 빠르면 cutoff를 올린다. `mocap_survey.md`에 적어 둔 "6Hz면 빠른 동작이 뭉개진다"는 문제에 대한 직접적인 대안이다.
- Mac: 문제 없음. 시간: 2~3h (구현 30분, 파라미터 2~3개 조합 비교가 대부분).
- 한 줄 실험: A3 줄에서 필터만 교체. 지표는 jitter_ms2, joint_err_cm(가짜 데이터), 그리고 **점프 최고 높이가 깎이는 정도**(필터 전·후 엉덩이 궤적 최고점 차이). 서 있는 구간과 점프 구간의 떨림을 따로 재면 차이가 잘 보인다.
- 위험: 파라미터가 2개(min_cutoff, beta)라 설명은 쉬운데 단위가 속도에 묶여 있어 m 단위(world)와 px 단위(2D)에서 beta를 따로 잡아야 한다. Pose2Sim 기본값은 그쪽 데이터 단위 기준이라 그대로 쓰면 안 맞을 수 있다. 1차 필터를 두 번 건 것이라 2차 Butterworth 두 번(4차 상당)보다 고주파 차단이 약하다.

#### A3. Kalman 필터 + RTS 스무더
- 출처: Pose2Sim `filtering.py`의 `kalman_filter` (BSD-3, 확인함) — 등가속도 모델(위치·속도·가속도), `filterpy`의 `batch_filter` → `rts_smoother` 호출. 기본 `measurement_noise 20`, `trust_ratio 500`.
- filterpy: https://github.com/rlabbe/filterpy , MIT (확인함). **`requirements.txt`가 `numpy`, `scipy`** 이고 PyPI 메타데이터도 scipy를 요구한다 → 이 Mac에서는 import가 안 될 가능성이 높다.
- 빌릴 것: 라이브러리가 아니라 식. `rts_smoother`의 핵심은 뒤에서 앞으로 도는 **4줄**이다 (`Pp = F P Fᵀ + Q`, `K = P Fᵀ Pp⁻¹`, `x += K (x_next − F x)`, `P += K (P_next − Pp) Kᵀ`). 예측·갱신까지 합쳐 numpy로 40~50줄.
- 우리에게만 있는 이점: 관측 잡음 R을 프레임마다 바꿀 수 있어서 **visibility가 낮은 관절을 덜 믿게** 만들 수 있다. docs/project_notes.md 파이프라인 2번에 "visibility 낮은 관절은 더 강하게"라고 적어 두었지만 지금 `postprocess.py`는 visibility를 쓰지 않는다. 빈 프레임도 "갱신 없이 예측만" 하면 보간과 필터가 한 틀에서 된다.
- Mac: 문제 없음 (33관절 × 3축 × 수백 프레임, 순수 numpy 루프로 충분).
- 시간: 4~5h. 한 줄 실험: A3에서 필터만 교체 + visibility 가중 켜기/끄기. 지표는 jitter, joint_err, 그리고 visibility 낮은 관절만 모은 오차.
- 위험: 잡음 두 개(Q, R) 튜닝이 Butterworth cutoff 하나보다 설명하기 어렵다. 가짜 데이터는 visibility가 전부 0.99라 **가중의 효과를 보려면 가짜 데이터에 "가려진 관절(visibility 낮음 + 잡음 큼)"을 추가해야 한다.** 구두시험에서 Kalman 이득을 설명할 자신이 없으면 A2가 낫다.

#### A4. 가속도 최소화 필터 (Whittaker–Henderson)
- 출처: Pose2Sim `filtering.py`의 `acc_minimizing_filter_1d` (BSD-3, 확인함. 주석에 AddBiomechanics에서 착안했다고 적혀 있음).
- 내용: `‖y − x‖² + λ‖D²y‖²`를 최소화 = `(I + λ DᵀD) y = x` 한 번 풀기. `λ = (fps / (2π·cutoff))⁴`로 cutoff와 연결.
- 빌릴 것: 약 15줄. 원본은 `scipy.sparse`를 쓰지만 프레임 수가 수백~수천이면 `np.linalg.solve`(밀집 행렬)로 충분하다.
- 왜 눈에 띄나: 우리 떨림 지표가 "가속도 크기 평균"인데, 이 필터는 **그 지표를 직접 줄이는** 식이다. "원래 값에서 멀어지지 않기 + 가속도 작게"라는 한 문장으로 설명된다. 위상 지연이 원래 없다.
- 시간: 1~2h. 한 줄 실험: A3에서 필터만 교체, 지표 동일.
- 위험: 지표를 직접 최적화하므로 떨림 숫자가 좋아지는 건 당연하다. joint_err와 점프 최고 높이로 "과하게 뭉개지 않았는지"를 같이 보여야 한다. 실제 주파수 응답은 Butterworth와 거의 비슷해서 표에서 차이가 안 날 수 있다.

#### A5. Hampel 임계값 (작은 발견)
- Pose2Sim `hampel_filter` 기본값은 `window_size=7, n_sigma=2` (수정 z점수 `0.6745·|x−중앙값|/MAD > 2`). 우리는 `n_sigma=3.0` + 최소 허용폭 1cm다.
- docs/project_notes.md에 "22개 중 16개 잡음"이라고 적혀 있다. `n_sigma` 2 ↔ 3은 인자 하나만 바꾸는 실험이다 (잡은 개수, spike_err_cm, 정상 프레임을 잘못 건드린 수). 30분.

### B. 평가 지표 (보고서용, 가장 싸고 효과 큼)

| 지표 | 출처 (확인한 파일) | 라이선스 | 정의 | 우리 것과 차이 |
|---|---|---|---|---|
| Jitter | WHAM `lib/eval/eval_utils.py` `compute_jitter` | MIT (확인함) | 위치의 **3차 차분** × fps³ 의 관절 평균, 10으로 나눠 표기 (단위 10 m/s³) | 우리는 2차 차분(가속도). 논문 표와 같은 정의로 한 열 추가 가능 |
| Foot sliding | 같은 파일 `compute_foot_sliding` | MIT | 정답에서 발이 프레임당 1cm 미만 움직인 프레임을 접촉으로 보고, 그 프레임에서 예측 발의 이동량 | 우리는 2D 접촉 판정 기준의 수평 속도(cm/s). 정답 기준 접촉으로 한 번 더 재면 "판정이 맞아서 좋아 보이는 것"이 아님을 보일 수 있다 |
| Skating ratio | korrawe/guided-motion-diffusion `data_loaders/humanml/utils/metrics.py` `calculate_skating_ratio` | MIT (확인함) | 발 높이 5cm 미만이고 수평 속도가 임계값(코드 값 0.50 m/s, 5프레임 평균) 넘는 프레임의 비율 | 속도 평균이 아니라 **미끄러진 프레임 비율**. 코드 주석에는 "20 cm/s"라고 적혀 있어 값과 주석이 다르다. 임계값은 우리가 정해서 명시해야 한다 |
| Accel error | VIBE `lib/utils/eval_utils.py` `compute_error_accel` | **비상업 연구용 MPI 라이선스** (확인함) | 예측과 정답의 2차 차분 차이의 크기 | 식 3줄이라 코드를 복사할 필요 없이 직접 쓴다. 같은 함수가 WHAM 파일(MIT)에도 있다 |
| MPJPE / PA-MPJPE | WHAM 같은 파일 `compute_similarity_transform`, `align_by_pelvis` | MIT | 골반 정렬 후 관절 평균 오차 / Procrustes 정렬 후 오차 | 우리 joint_err_cm가 사실상 MPJPE. PA-MPJPE를 추가하면 "기울기 보정(A6)이 줄인 오차는 회전 성분"임을 숫자로 분리할 수 있다 |
| 접촉 판정 (속도 기준) | EricGuo5513/HumanML3D `motion_representation.ipynb`의 `foot_detect` | MIT (확인함) | 발 관절의 프레임 간 이동 제곱합이 임계값보다 작으면 접촉 (높이 조건은 주석 처리돼 있음) | 우리 2D 화면 높이 판정과 **다른 방식의 기준선**으로 쓸 수 있다 (C1) |

- 빌릴 것: 각 3~30줄. `calculate_skating_ratio`는 `scipy.ndimage.uniform_filter1d`를 쓰므로 `np.convolve`로 바꾼다. WHAM 함수는 torch 텐서 기준이라 numpy로 옮긴다.
- P번호: 평가 전체 (P4, P7 중심). Mac: 문제 없음. 시간: 1~2h.
- 쓰는 법: `ablation.py`의 `metrics()`에 열 추가. 새 처리 단계가 아니라서 기존 A0~A8 줄이 전부 다시 계산된다.
- 위험: 지표가 늘면 4장에 다 못 넣는다. 본문은 기존 열 유지, 새 열은 "논문 정의로도 같은 경향"이라는 한 문장 + 부록 표. WHAM/GMD는 SMPL 메시 정점이나 22관절 기준이라 **발 관절 인덱스를 우리 것(29~32)으로 바꿔야 하고**, 그 순간 논문 숫자와 직접 비교는 못 한다 ("정의만 같음"이라고 써야 함).

### C. 발 접촉·발 고정 (P1, P7)

#### C1. 속도 기준 접촉 판정 (HumanML3D `foot_detect`)
- 빌릴 것: 10줄. 우리 `foot_contact_each`(2D 화면 높이)와 **AND/OR로 합치거나 비교 기준**으로.
- 한 줄 실험: 접촉 판정만 교체 → 가짜 데이터의 정답 접촉과 비교한 정확도/F1, 그리고 이어지는 slide_cms·hip_rmse_flight.
- 위험: world 좌표는 엉덩이 기준이라 스쿼트 중에는 발이 world에서 위아래로 움직인다 (몸이 내려가는 게 발이 올라오는 걸로 보임). 수평(x,z) 속도만 써야 한다. 이미 `foot_lock`의 `still` 조건이 같은 생각이라 **새로 얻는 게 작다.** 우선순위 낮음.

#### C2. Kovar 2002 "Footskate Cleanup" (UW Footskate Solver)
- URL: https://research.cs.wisc.edu/graphics/Gallery/FootskateSolver/ — C++ 7파일, BSD 형식 라이선스(페이지에 전문 게시, 확인함).
- 빌릴 것: 코드가 아니라 설계 두 가지. (1) 구속이 켜지고 꺼질 때 **앞뒤 프레임으로 보정량을 섞어** 불연속을 막는다 → 우리 `ramp`와 같은 생각, 근거로 인용 가능. (2) 다리를 거의 다 폈을 때 무릎이 튀는 걸 막으려고 **다리 길이를 조금 늘이는 걸 허용**한다.
- 우리 코드와의 관계: `foot_lock`은 `dist`를 `L1+L2−1e-4`로 잘라 낸다. 서 있는 자세는 다리가 거의 펴져 있어서, 디딘 자리가 조금만 멀어도 잘림이 걸리고 발목이 디딘 자리에 못 닿는다. docs/project_notes.md의 "미끄러짐 25.7 → 1.9cm/s"에서 남은 1.9가 여기서 나오는지 확인해 볼 만하다 (**추정이고 확인하지 않았다**).
- 한 줄 실험: `foot_lock`에 "최대 2% 늘이기 허용" 옵션 → slide_cms, bone_cv_pct(늘어난 만큼 나빠짐), 무릎 각속도 최댓값.
- 시간: 2h. 위험: 뼈 길이 고정(A5)과 서로 반대 방향이라 표에서 bone_cv가 0이 아니게 된다. 설명이 필요하다.

#### C3. 상용 도구의 발 고정 방식 (코드 없음, 설계 참고)
- **DeepMotion Animate 3D**: Foot Locking 모드가 Auto / Always / Never / Grounding 네 가지 (문서 확인). Never는 "공중·수중 동작", Grounding은 "고정은 끄고 바닥에 붙이기만". → 우리 단계와 대응: Auto = `foot_lock` + `height`, Grounding = `--no-footlock`, 제공 코드 = Always에 가까움(항상 발을 바닥에). **"제공 코드는 상용 도구의 Always 모드와 같고, 점프에는 Auto/Never가 필요하다"** 는 한 문장으로 문제 정의를 뒷받침할 수 있다.
- **Rokoko Studio Locomotion 필터**: 왼발/오른발 고정 구간을 키로 편집하고, **두 발 다 고정이 아닌 구간에는 "jumping arc"를 만들어 넣는다** (지원 문서 확인). → D2의 근거.
- **Plask**: 영상 추출 옵션에 Foot lock 체크박스 (문서 확인). **Cascadeur**: 발 미끄러짐을 고정 보간으로 수동 정리 (문서 확인).
- 위험: 전부 내부 알고리즘은 비공개다. "이름과 옵션이 이렇다"까지만 말할 수 있다. Rokoko Vision·DeepMotion 무료 구간으로 같은 영상을 돌려 비교하는 건 가능하지만 직접 해 보지 않았고, 영상을 외부 서비스에 올리는 일이다.

### D. 높이·이동 복원 (P1, P9)

#### D1. solvePnP로 몸의 카메라 기준 위치 구하기
- 출처: ganeshsar/UnityPythonMediaPipeBodyPose `mediapipebody/body.py` (MIT, 확인함). MediaPipe 이슈 #4135·#3434에서도 같은 방법을 안내한다 (world 3D + 2D + 카메라 파라미터 → 이동 벡터).
- 빌릴 것: 약 25줄. `cv2.solvePnP(world 33점, 화면 33점, 가짜 카메라 행렬, flags=SOLVEPNP_SQPNP)` → 이동 벡터 t. 카메라 행렬은 `초점거리 = 화면 너비 × 0.6`, 중심 = 화면 가운데로 **가정**한다 (원본 코드도 그렇게 한다).
- 해결하는 것: P9(이동 없음)와 P1의 다른 풀이. 지금 `height()`는 "화면 px × m/px"(약한 원근 가정)인데, PnP는 매 프레임 33점 전체로 t_y를 구한다.
- Mac: `cv2`만 필요, 문제 없음. 시간: 3~4h.
- 한 줄 실험: 높이 복원 방법만 교체 (px×m/px ↔ PnP t_y) → hip_rmse_flight_cm, jump_cm. 수평 이동(t_x)은 걷는 영상이 있어야 평가 가능.
- 위험: 초점거리를 모른다. 세로(y) 이동은 초점거리 오차에 덜 민감하지만 깊이(t_z)는 크게 흔들린다. 프레임마다 독립으로 풀어서 떨림이 크다 → 다시 필터 필요. **가짜 데이터가 정사영이라 지금은 공정하게 검증 못 한다** (원근 투영으로 2D를 다시 만들어야 함). 현재 방법이 가짜 데이터에서 이미 RMSE 0.69cm라 개선 여지를 보이기 어렵다.

#### D2. 공중 구간 포물선 맞추기 (Rokoko "jumping arc" + 물리)
- 빌릴 것: 아이디어만. 공중 프레임의 엉덩이 높이 측정값 h(t)에 `h₀ + v₀t − ½gt²` (g 고정, 미지수 2개)를 최소제곱으로 맞춘다. 직접 20줄.
- 해결하는 것: P1의 잡음. 지금은 공중 프레임마다 2D 측정값을 그대로 쓴다. 포물선은 공중 구간 전체를 2개 숫자로 묶어서 프레임별 잡음을 평균한다. 지금 검증용으로만 쓰는 g·T²/8을 **보정에도 쓰는** 셈이다.
- 시간: 2h. 한 줄 실험: A8 다음 줄 "+ballistic". hip_rmse_flight_cm, jump_cm, 그리고 맞춘 포물선과 측정값의 잔차(= 2D 측정이 얼마나 물리와 맞는지).
- 위험: (1) 포물선을 따르는 건 무게중심이지 엉덩이가 아니다. 공중에서 다리를 접으면 엉덩이는 포물선에서 몇 cm 벗어난다. (2) **가짜 데이터의 정답이 정확히 포물선 + 편 다리라서 가짜 데이터에서는 무조건 좋아 보인다.** 이 실험은 실제 영상의 잔차로 평가해야 정직하다. (3) 이륙·착지 프레임 경계가 한 프레임 틀리면 맞춤이 틀어진다.

#### D3. 실제 키로 축척 보정 (Sports2D 방식)
- 출처: davidpagnon/Sports2D README (BSD-3, 확인함). "픽셀 → 미터 변환은 참가자의 실제 키 ÷ 화면 속 키(px)", `--first_person_height`. 바닥 각도(`--floor_angle auto`)와 바닥 높이도 보행 운동학에서 자동 추정한다고 적혀 있다.
- 우리와의 관계: 지금 m/px는 "world 다리 길이 ÷ 화면 다리 길이"다. world 좌표의 미터는 MediaPipe 모델이 추정한 값이라 **내 실제 몸 크기와 다를 수 있다.** 그러면 점프 높이도 같은 비율로 틀린다. docs/project_notes.md 5번에도 "내 키[m] / 화면 속 키[px]"라고 적어 두었지만 구현은 world 다리 길이를 쓴다.
- 빌릴 것: 아이디어 + 인자 하나(`--height-m 1.xx`). 10줄.
- 한 줄 실험: 축척만 교체 → 실제 영상에서 jump_cm과 물리식 g·T²/8의 차이. (가짜 데이터는 축척이 정확히 맞아서 차이가 안 난다.)
- 위험: Sports2D는 RTMPose 계열 2D 추정기를 쓰는 도구라(README에 MediaPipe 언급 없음) 도구 자체는 못 쓴다. "화면 속 키"는 머리 꼭대기 관절이 없어서 코~발끝 등으로 근사해야 한다.

#### D4. 체공 시간 방법의 오차 (검증식의 한계, 보고서 한계 논의용)
- h = g·T²/8 (= T² × 1.22625)은 My Jump 앱 등이 쓰는 표준 식이다. 다만 (a) **착지 때 다리를 굽히면 체공 시간이 길어져 과대평가**된다 (한 연구에서 평균 +2.5cm), (b) 프레임률이 낮으면 오차가 커진다 (120Hz에서 기술 오차 1.4%, 240Hz 이상이면 무시 가능).
- 30fps에서 한 프레임(33ms) 틀리면 T = 0.4s 기준 높이가 약 g·T·ΔT/4 ≈ 3cm 달라진다 (직접 계산). 즉 **물리식은 ±3cm짜리 기준**이고, 우리 결과가 그 안에 들어오면 "일치"라고 말할 수 있다. 60fps로 찍으면 절반.

### E. 카메라가 움직일 때 (P1의 전제 "카메라 고정"이 깨질 때)

#### E1. 배경 특징점으로 전역 움직임 보정 (GMC)
| 구현 | URL | 라이선스 | 메모 |
|---|---|---|---|
| BoT-SORT 원본 | https://github.com/NirAharon/BoT-SORT (`tracker/gmc.py`) | **MIT** (확인함) | 315줄. `applySparseOptFlow`: `goodFeaturesToTrack` → `calcOpticalFlowPyrLK` → `estimateAffinePartial2D(RANSAC)`. `applyFeaures`(ORB)는 **검출된 사람 상자 영역을 마스크에서 0으로** 지운다 |
| Ultralytics 판 | https://github.com/ultralytics/ultralytics (`ultralytics/trackers/utils/gmc.py`) | **AGPL-3.0** (파일 머리말 확인) | 같은 알고리즘을 정리한 것. 복사하면 AGPL이 따라온다 → 원본(MIT)을 참고할 것 |
| vidstab | https://github.com/AdamSpannbauer/python_video_stab | MIT (확인함) | PyPI 1.7.4 (2021-09가 마지막). `imutils` 필요. 영상 자체를 안정화해 새 파일로 쓰는 도구라 우리 용도(2D 좌표만 보정)에는 과하다. 사람 영역을 빼는 기능이 있는지는 확인하지 못함 |
- 빌릴 것: sparse optical flow 경로 약 60줄 + "사람 상자는 특징점에서 제외"라는 생각. 프레임 간 2×3 변환을 누적해서 **2D 관절 좌표를 첫 프레임 기준으로 되돌린다.** 그 뒤 `detect_contact`·`height`는 그대로.
- 사람 마스크: MediaPipe 2D 관절의 최소·최대 상자를 조금 키워서 쓰면 된다 (`enable_segmentation=True`의 마스크를 쓰면 더 정확하지만 느려진다).
- Mac: OpenCV CPU로 충분 (프레임당 수 ms~수십 ms 예상, 재 보지 않음). 시간: 4~6h (추출 단계에서 프레임을 다시 읽어야 해서 `extract.py`도 고쳐야 함).
- 한 줄 실험: **같은 점프를 삼각대와 손에 든 폰으로 동시에** 찍기 → 손 영상에서 보정 끔/켬의 jump_cm을 삼각대 영상 결과와 비교. 가짜 데이터로 하려면 2D에 부드러운 전역 이동을 더하고 "추정된 변환"을 정답 변환 + 잡음으로 흉내 내야 한다.
- 위험: 배경에 무늬가 없으면(흰 벽) 특징점이 안 잡힌다. 아핀(평행이동·회전·크기)은 카메라가 **돌기만 할 때** 근사고, 걸으면서 찍으면 시차 때문에 틀린다. 누적 오차(드리프트). 점프하는 사람의 그림자가 바닥 특징점으로 잡힐 수 있다.
- 판단: **파이널 프로젝트 영상을 삼각대로 찍는다면 필요 없다.** README에 이미 "카메라 고정"이 촬영 규칙으로 있다. 손으로 찍은 영상이 섞일 때만 한다.

#### E2. 장면 전환 감지 (PySceneDetect)
- URL: https://github.com/Breakthrough/PySceneDetect — BSD-3-Clause (확인함). PyPI `scenedetect` 0.7.3 (2026-11-08), Python ≥ 3.10, 의존성 `click, numpy, opencv-python, platformdirs, tqdm`.
- 빌릴 것: `from scenedetect import detect, ContentDetector; detect(path, ContentDetector())` 두 줄. 빠른 카메라 움직임에는 `AdaptiveDetector`가 낫다고 README에 적혀 있다.
- 해결하는 것: 컷이 있는 영상(유튜브 편집본)에서 필터·보간이 **컷을 넘어 번지는 것**을 막는다 (P8의 "긴 공백은 구간 분리"와 같은 종류).
- 판단: 직접 찍은 한 컷 영상에는 필요 없다. 파이널 프로젝트 C단계(유튜브 사전학습 데이터)에서는 쓸모 있다 → 이 과제가 아니라 그쪽 저장소의 할 일.
- 위험: `opencv-python`을 의존성으로 끌어온다. mediapipe 쪽이 `opencv-contrib-python`을 쓰면 **같은 `cv2`를 두 패키지가 덮어쓰는 충돌**이 날 수 있다 (`pip install --no-deps scenedetect`로 피할 수 있을 것으로 보이나 해 보지 않음).

### F. 캐릭터에 입히기 (보너스: "Unity 등으로 시각화 개선")

과제 보너스에 Unity 시각화가 명시돼 있다. 다만 교수님 Unity 프로젝트가 이미 CSV(관절 좌표)를 받아 캐릭터를 움직이므로, **회전 계산 코드를 새로 빌릴 필요가 있는지부터 의심해야 한다.**

| 후보 | URL | 라이선스 | 무엇인가 | 판단 |
|---|---|---|---|---|
| 교수님 Unity 프로젝트 | (로컬 `AI_ML_Unity_Final/UnityProject`, 이 환경에는 없음) | — | `_target.csv` 형식을 읽어 리깅된 캐릭터 구동 | **1순위.** `export_unity_csv`가 이미 같은 형식. raw / 제공 / ours 세 CSV를 차례로 재생해 녹화. 2~3h. CSV 로더가 실제로 y≥0 이외 값이나 프레임 수 변화를 받는지는 **확인 못 함** |
| UPose | https://github.com/digitalworlds/UPose | MIT (확인함) | MediaPipe world 좌표 → 관절 회전(파이썬) → Unity로 스트리밍. `UPose.md`에 "뼈 방향 벡터를 부모 로컬 좌표로 옮겨 두 각도 계산, 비틀림(twist)은 좌표만으로는 못 구함"이라는 설명이 있음. PyPI `upose` 0.1.0 | 회전이 꼭 필요할 때의 참고서. 실시간 스트리밍 구조라 우리 오프라인 파일과는 연결 코드를 따로 써야 함. 파이썬 소스 파일 경로는 확인 못 함 |
| video2bvh `bvh_skeleton/` | https://github.com/KevinLTT/video2bvh | MIT (확인함) | 3D 관절 좌표 → BVH. `cmu_skeleton.py`(289줄) + `math3d.py`(144줄) + `bvh_helper.py`(76줄), numpy만 사용. 초기 뼈 길이를 시퀀스 평균으로 잡고 관절마다 방향 벡터 두 개로 회전 행렬 → 쿼터니언 → 오일러 | BVH가 필요하면 가장 현실적. 단 입력이 H36M 17관절/CMU 골격이라 **33관절 → 17관절 매핑**(골반·척추·목은 중점으로 합성)을 써야 함. 6~10h |
| Kalidokit | https://github.com/yeemachine/kalidokit | MIT (확인함) | MediaPipe 관절 → VRM/Live2D 회전 (TypeScript). `calcLegs.ts`는 구면좌표로 다리 각도를 구하고 사람 관절 한계로 clamp | README 첫머리에 **"공식적으로 deprecated"** 라고 적혀 있음. JS라 파이프라인에 못 넣음. clamp 아이디어만 참고 |
| ganeshsar/UnityPythonMediaPipeAvatar | https://github.com/ganeshsar/UnityPythonMediaPipeAvatar | MIT (확인함) | 파이썬 MediaPipe → Unity Humanoid 아바타. 보정용 포즈 따라하기 필요 | README에 "Tracking4All로 대체됨"이라고 적혀 있음. 실시간용 |
| DigiHuman | https://github.com/Danial-Kord/DigiHuman | GPL-3.0 + 비상업 조건 (README 기재, LICENSE 파일은 직접 열지 않음) | MediaPipe + Unity 전신·얼굴 | 라이선스 때문에 코드 복사 금지. 구조만 참고 |

- BVH/FBX로 가는 길의 공통 위험: 좌표만으로는 **팔다리 비틀림과 발목·손목 방향이 정해지지 않는다** (UPose 문서가 명시). 손 관절(17~22)과 발 관절(29~32)로 방향을 보충해야 하고, 그 관절들이 가장 떨린다. 좌우 반전, 축 방향(Unity 왼손 좌표계), T-포즈 기준 차이로 디버깅 시간이 길다.
- 한 줄 실험이 되나: 안 된다. 수치 지표가 아니라 영상 비교다. "같은 캐릭터, 같은 카메라, CSV만 교체"로 before/after 영상을 만든다.

### G. 추출 단계: MediaPipe Tasks `PoseLandmarker` VIDEO 모드

- 문서: https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker/python (Apache-2.0)
- 확인한 사실
  - API: `PoseLandmarkerOptions(base_options=BaseOptions(model_asset_path=...), running_mode=RunningMode.VIDEO, num_poses=1)` → `detect_for_video(mp_image, timestamp_ms)`. 타임스탬프는 단조 증가해야 한다. 결과에 `pose_landmarks`(정규화 2D)와 `pose_world_landmarks`(미터, 엉덩이 중점 원점)가 둘 다 있다. 모델은 lite/full/heavy `.task` 파일을 **직접 내려받아** 지정한다.
  - 소스 `mediapipe/tasks/cc/vision/pose_landmarker/pose_landmarker_graph.cc`(master)에 `num_poses == 1`이면 `set_smooth_landmarks(use_stream_mode())`가 있다 → **현재 master에서는 VIDEO/LIVE_STREAM + 1명일 때 스무딩이 켜진다.**
  - PyPI 최신은 1.2.3 (2026-11-11). 지금 `.venv`는 0.10.21.
- 확인 못 한 것 (검색 결과로만 본 것)
  - 스무딩이 정확히 어느 릴리스부터 들어갔는지. 이슈 #4507의 2026-11-15 답글은 "1.2.3부터"라고 하지만 직접 설치해 확인하지 않았다. 2023년에 열린 같은 이슈는 "Tasks로 옮겼더니 스무딩 옵션이 없고 더 떨린다"는 내용이다.
  - **`mp.solutions`가 0.10.31부터 패키지에서 삭제됐다**는 것 (이슈 #6192의 관리자 답글과 블로그 글에서 확인, 직접 설치는 안 함).
- 의미: 제공 코드(`p1_create_raw_keypoints.py`)가 `mp.solutions`를 쓰므로 **`.venv`의 mediapipe를 올리면 제공 코드가 깨진다.** Tasks와 비교하려면 가상환경을 하나 더 만들어야 한다.
- 한 줄 실험(한다면): 같은 영상, 레거시(complexity 2) ↔ Tasks(heavy) → raw 떨림, 검출률, 처리 시간.
- 판단: **이번 과제에서는 하지 않는다.** 과제는 후처리 비교인데 추출기를 바꾸면 "한 번에 하나만" 원칙이 흐려지고, 환경이 둘로 갈린다. README에 "0.10.21에 고정해야 하는 이유" 한 줄만 적어 두면 충분하다.

### H. 보거나 열어 봤지만 쓰지 않을 것 (4절에 이유)
UnderPressure, footskate_reducer, contact-human-dynamics, SmoothNet, filterpy(라이브러리로), Ultralytics GMC.

## 3. 남은 1~2주 우선순위

전제: **실제 영상 촬영 → 필수 항목(raw vs 제공 코드) 재생성**이 아직 안 끝났다. 아래는 전부 그 뒤의 보너스다.

1. **지표 추가 (B)** — 1~2h, 영상 없이 지금 가능. 처리 단계는 안 건드리고 `ablation.py` 열만 늘린다. "논문에서 쓰는 정의(jerk 기반 jitter, foot sliding, PA-MPJPE)로도 같은 결론"이라는 문장이 보고서에 생긴다. 실패할 일이 거의 없다.
2. **MediaPipe 내부 스무딩 끄고 켜기 (A1)** — 1h, 실제 영상 필요. "raw가 이미 One Euro를 거친 값"이라는 건 문제 찾기(슬라이드 1) 자체를 더 정확하게 만든다. 2D/3D 지연 차이 가설이 맞으면 높이 복원 설명도 달라진다.
3. **필터 비교: Butterworth 6Hz ↔ 양방향 One Euro (A2)** — 2~3h. 과제 보너스 예시가 "smoothing"이고 docs/project_notes.md 파이프라인 2번에 One Euro를 이미 후보로 적어 뒀다. 결과가 "Butterworth로 충분했다"로 나와도 그대로 실험 한 줄이다. 시간이 남으면 A4(가속도 최소화, +1h)를 세 번째 열로.
4. **공중 구간 포물선 맞추기 (D2) + 실제 키 축척 (D3)** — 합쳐서 2~3h. 실제 영상에서 물리식과의 차이가 클 때만 의미가 있다. 실제 영상 결과를 먼저 보고 결정한다.
5. **(조건부) 카메라 움직임 보정 (E1)** — 4~6h. 파이널 프로젝트 영상 중에 손으로 든 영상이 있을 때만.

Unity 영상(F)은 위와 별개로, 교수님 프로젝트에 CSV 세 개를 넣어 녹화하는 것까지만 한다 (2~3h).

하지 않아도 되는 순서로 버리기: 5 → 4 → 3. 1과 2는 싸서 남긴다.

## 4. 끌리지만 피할 것

| 후보 | 왜 끌리나 | 왜 피하나 |
|---|---|---|
| **UnderPressure** (InterDigital) — 발 접촉 검출 + 지면반력 + footskate cleanup | 우리 P7을 통째로 푸는 학습 모델, 사전학습 가중치 제공 | `LICENCE.txt`가 **"Limited Software Evaluation License"** (기초 연구 목적 한정, 상업 사용 제외, 확인함). PyTorch 1.10 + 자체 골격(Xsens 계열) 입력 → 33관절에서 변환 필요. 모델 내부를 구두시험에서 설명 못 함 |
| **footskate_reducer** (Zou et al., WACV 2020) | 2D 관절로 발 접촉을 검출하는 신경망 — 우리 2D 접촉 판정과 같은 문제 | OpenPose 1.2 BODY_25 입력 전제, 단계마다 다른 파이썬 환경 필요(README). 라이선스 파일을 확인하지 못함 |
| **contact-human-dynamics** (Rempe et al., ECCV 2020) | 접촉 검출 + 물리 최적화 | Monocular Total Capture 포크 + TOWR(C++ cmake 빌드) 필요. 1~2주 안에 Mac에서 못 올린다 |
| **SmoothNet** | 학습된 시간 필터, 논문 표에서 가속도 오차가 크게 줄어듦 | Apache-2.0(확인함)이라 라이선스는 괜찮지만, 가중치가 SMPL/H36M 추정기 출력으로 학습됨. MediaPipe 33관절에 그대로 맞는지, Apple Silicon에서 도는지 **확인 못 함**. "왜 좋아졌는지"를 설명할 수 없는 블랙박스라 이 과제 취지와 안 맞는다 |
| **filterpy를 pip로 설치** | Kalman/RTS가 두 줄 | scipy에 의존 (requirements.txt 확인) → 이 Mac에서 import 실패 가능. 필요한 식은 numpy 40줄 |
| **Pose2Sim `filtering.py`를 그대로 import** | 필터 8종이 한 파일에 | 파일 맨 위에서 scipy·statsmodels·filterpy·Pose2Sim.common을 import. 함수 본문만 옮겨야 한다 |
| **Ultralytics `gmc.py` 복사** | 깔끔하게 정리된 GMC 클래스 | AGPL-3.0. 같은 알고리즘의 MIT 원본(BoT-SORT)이 있다 |
| **MediaPipe 1.x로 올리기 / Tasks API 전환** | 최신, 모델 선택 가능 | 제공 코드가 `mp.solutions`에 의존 → 필수 항목이 깨진다 (G절) |
| **BVH/FBX 내보내기 + Mixamo 리타깃** | 결과물이 화려함 | 6~10h + 비틀림·축 문제 디버깅. 교수님 Unity 프로젝트가 이미 CSV를 받는다. 수치 지표로 평가할 수 없어 "before → after 실험"이 안 된다 |
| **solvePnP 이동 복원을 본문에** (D1) | P9를 "한계"에서 "해결"로 바꿈 | 초점거리 가정, 깊이 떨림, 걷는 영상이 없으면 평가 불가. 가짜 데이터가 정사영이라 검증도 새로 만들어야 한다. 한계 논의에 "이런 방법이 있다"로만 쓴다 |
| **WHAM/GVHMR/TRAM 결과를 정답 삼아 비교** | 고품질 기준선 | NVIDIA GPU 필요 (기존 조사). MediaPipe 기반 조건에서도 벗어난다 |
| **상용 서비스(Rokoko Vision, DeepMotion)에 영상 올려 비교** | 무료 구간 있음 (Rokoko Vision: 월 30초, 가격 페이지 확인) | 내 영상을 외부 서비스에 올리는 일이고 출력 골격이 달라 수치 비교가 안 된다. 하려면 본인 판단으로, 나란히 놓은 영상 한 컷 정도 |

## 5. 확신이 없는 것 (다시 확인 필요)

1. 별 수, 최근 커밋, 보관 여부: 어떤 저장소도 확인하지 못했다.
2. Casiez OneEuroFilter의 저장소 수준 라이선스: 파이썬 파일 머리말과 pyproject 분류자는 BSD-3이지만 루트 LICENSE 파일은 시도한 경로에서 404였다.
3. MediaPipe Tasks 스무딩이 들어간 릴리스 번호, `mp.solutions` 삭제 시점(0.10.31): 이슈 답글과 블로그로만 확인. master 소스에 스무딩 코드가 있는 것만 직접 봤다.
4. A1의 "2D와 world 필터 지연이 달라 높이 복원에 영향" — 설정값이 다르다는 사실에서 나온 가설이다. 측정하지 않았다.
5. C2의 "남은 미끄러짐 1.9cm/s가 다리 길이 잘림 때문" — 추정이다.
6. 교수님 Unity 프로젝트의 CSV 로더가 우리 CSV(공중에서 발 y > 0, 보간으로 프레임 수가 다름)를 문제없이 읽는지: 프로젝트가 이 환경에 없어 보지 못했다.
7. UPose의 파이썬 소스 위치와 줄 수, vidstab에 사람 영역 제외 기능이 있는지, footskate_reducer·DigiHuman의 LICENSE 파일 내용.
8. PySceneDetect 설치 시 `opencv-python`과 `opencv-contrib-python` 충돌 여부와 `--no-deps` 회피책: 해 보지 않았다.
9. GMC의 Mac 처리 속도, One Euro·Kalman이 Butterworth보다 실제로 나은지: 전부 실행 전 예상이다.

## 6. 출처 (실제로 연 것)

소스·라이선스 파일 (raw.githubusercontent.com에서 내려받아 읽음)
- https://raw.githubusercontent.com/casiez/OneEuroFilter/main/README.md , `/main/python/OneEuroFilter/OneEuroFilter.py` , `/main/python/pyproject.toml` , `/main/python/README.md`
- https://raw.githubusercontent.com/jaantollander/OneEuroFilter/master/python/one_euro_filter.py , `/master/LICENSE`
- https://raw.githubusercontent.com/perfanalytics/pose2sim/main/Pose2Sim/filtering.py , `/main/LICENSE`
- https://raw.githubusercontent.com/rlabbe/filterpy/master/filterpy/kalman/kalman_filter.py , `/master/LICENSE` , `/master/requirements.txt`
- https://raw.githubusercontent.com/yohanshin/WHAM/main/lib/eval/eval_utils.py , `/main/LICENSE`
- https://raw.githubusercontent.com/mkocabas/VIBE/master/lib/utils/eval_utils.py , `/master/LICENSE`
- https://raw.githubusercontent.com/korrawe/guided-motion-diffusion/main/data_loaders/humanml/utils/metrics.py , `/main/LICENSE`
- https://raw.githubusercontent.com/EricGuo5513/HumanML3D/main/motion_representation.ipynb , `/main/LICENSE`
- https://raw.githubusercontent.com/google-ai-edge/mediapipe/master/mediapipe/modules/pose_landmark/pose_landmark_filtering.pbtxt
- https://raw.githubusercontent.com/google-ai-edge/mediapipe/master/mediapipe/tasks/cc/vision/pose_landmarker/pose_landmarker_graph.cc
- https://raw.githubusercontent.com/google-ai-edge/mediapipe/master/mediapipe/python/solutions/pose.py , `/master/mediapipe/util/filtering/one_euro_filter.cc` , `/master/LICENSE`
- https://raw.githubusercontent.com/NirAharon/BoT-SORT/main/tracker/gmc.py , `/main/LICENSE`
- https://raw.githubusercontent.com/ultralytics/ultralytics/main/ultralytics/trackers/utils/gmc.py
- https://raw.githubusercontent.com/AdamSpannbauer/python_video_stab/master/README.md , `/master/LICENSE`
- https://raw.githubusercontent.com/Breakthrough/PySceneDetect/main/README.md , `/main/LICENSE`
- https://raw.githubusercontent.com/davidpagnon/Sports2D/main/README.md , `/main/LICENSE`
- https://raw.githubusercontent.com/ganeshsar/UnityPythonMediaPipeBodyPose/main/mediapipebody/body.py , `/main/LICENSE`
- https://raw.githubusercontent.com/ganeshsar/UnityPythonMediaPipeAvatar/main/LICENSE
- https://raw.githubusercontent.com/digitalworlds/UPose/main/UPose.md , `/main/LICENSE`
- https://raw.githubusercontent.com/KevinLTT/video2bvh/master/README.md , `/master/LICENSE` , `/master/bvh_skeleton/cmu_skeleton.py` , `math3d.py` , `bvh_helper.py` , `h36m_skeleton.py`
- https://raw.githubusercontent.com/yeemachine/kalidokit/main/README.md , `/main/LICENSE.md` , `/main/src/PoseSolver/calcLegs.ts`
- https://raw.githubusercontent.com/InterDigitalInc/UnderPressure/main/README.md , `/main/LICENCE.txt`
- https://raw.githubusercontent.com/cure-lab/SmoothNet/main/README.md , `/main/LICENSE`

PyPI 메타데이터
- https://pypi.org/pypi/mediapipe/json , `/OneEuroFilter/json` , `/scenedetect/json` , `/filterpy/json` , `/upose/json` , `/vidstab/json`

검색 결과로 읽은 페이지 (발췌본)
- MediaPipe Pose Landmarker 문서: https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker , https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker/python , https://ai.google.dev/edge/api/mediapipe/python/mp/tasks/vision/PoseLandmarkerOptions
- MediaPipe 레거시 종료 안내: https://developers.google.com/edge/mediapipe/solutions/guide
- MediaPipe 이슈: https://github.com/google-ai-edge/mediapipe/issues/4507 (Tasks 떨림·스무딩), /issues/6192 , /issues/6261 , /issues/6204 (`mp.solutions` 삭제), /issues/4135 , /issues/3434 (solvePnP·이동 복원)
- `mp.solutions` 삭제 버전 검증 글: https://eight-engineering-blog.com/p974
- PnP 설명: https://deepwiki.com/ganeshsar/UnityPythonMediaPipeBodyPose/3.1-body-tracking-implementation
- 리타깃 저장소 소개 페이지: https://github.com/digitalworlds/UPose , https://github.com/ganeshsar/UnityPythonMediaPipeAvatar , https://github.com/Danial-Kord/DigiHuman
- 발 접촉·footskate: https://github.com/vt-vl-lab/footskate_reducer , https://github.com/davrempe/contact-human-dynamics , https://research.cs.wisc.edu/graphics/Gallery/FootskateSolver/ , https://research.cs.wisc.edu/graphics/Papers/Gleicher/Mocap/cleanup.pdf
- 상용 도구: https://www.deepmotion.com/article/foot-locking , https://deepmotion.com/post/animate-3d-v2-6-release-foot-locking-modes , https://support.rokoko.com/hc/en-us/articles/4410415474321-Filters-explained , https://www.rokoko.com/products/vision , https://plask.ai/docs/4 , https://cascadeur.com/help/animation_pipeline/polishing
- 체공 시간 방법: https://www.mdpi.com/2076-3417/10/3/776 (착지 자세에 따른 과대평가), https://pmc.ncbi.nlm.nih.gov/articles/PMC10108745 (프레임률별 오차), https://www.nature.com/articles/s41598-023-46935-x (My Jump 메타분석)
