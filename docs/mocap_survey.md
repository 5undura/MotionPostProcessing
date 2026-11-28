# 기존 3D 모션 캡처 소프트웨어 조사 (2026-11-24)

목적: 이미 있는 영상 기반 mocap 프로그램이 어떤 단계로 나뉘어 있는지 보고,
내 후처리(`scripts/postprocess.py`)에서 빠진 단계와 근거를 찾는다.

## 1. 조사한 프로그램

| 이름 | 입력 | 핵심 구조 | 실행 환경 |
|---|---|---|---|
| RGB MoCap (toyxyz/toyxyz_RGBMocap, MIT) | 영상 1개 (선택: 여러 카메라) | 사람 찾기(YOLOv8x+OSNet 또는 SAM 3.1) → AI 모델로 3D 복원(ExMR / FlowHMR / GVHMR 중 선택, SMPL-X 몸 모델) → 발·손바닥 접촉 구간 편집 + 미끄러짐 보정(Apply Correction) → 캐릭터 리타깃(Mixamo/VRM/PMX) → FBX/BVH/VMD 내보내기 | Windows + NVIDIA GPU, 설치 용량 약 78GB. 비공식 macOS 포크 있음 |
| FreeMoCap (AGPL) | USB 카메라 여러 대 | 카메라 동기 녹화 → 2D 관절(MediaPipe/RTMPose) → 삼각측량으로 3D → 빈 프레임 선형 보간 → Butterworth 6Hz(4차, 앞뒤 2번) → 뼈 길이 고정(enforce_rigid_bones) → 무게중심 → Blender/BVH | CPU 가능 |
| Pose2Sim | 카메라 여러 대 | 2D 관절 → 삼각측량 → Hampel 이상치 제거(7프레임 창) → 필터(Butterworth 6Hz 기본, One Euro·Kalman 등 선택) → 마커 보강 → OpenSim 역기구학 | CPU 가능 |
| WHAM (CVPR 2024) | 영상 1개, 움직이는 카메라 | 2D 관절(ViTPose) + 이미지 특징 → 3D 몸 / SLAM으로 카메라 회전 추정 → 몸의 세계 좌표 이동 경로 → 발 접촉을 이용한 경로 보정(발 미끄러짐 줄이기) | NVIDIA GPU |
| GVHMR (SIGGRAPH Asia 2024) | 영상 1개 | WHAM과 같은 전처리 + 중력-시선 좌표계(위쪽 = 중력 방향으로 고정) + 손·발이 멈춰 있는지 예측(Stationary Label) → 미끄러짐 줄이기. 카메라가 고정이면 `-s` 옵션으로 카메라 추정 생략 | NVIDIA GPU |
| TRAM (ECCV 2024) | 영상 1개, 움직이는 카메라 | 사람을 가린(mask) 배경만으로 SLAM → 카메라 이동과 실제 크기 → 그 위에 사람 몸 복원 | NVIDIA GPU |
| PhysCap (SIGGRAPH Asia 2020) | 영상 1개 | 3D 자세 → 발끝·뒤꿈치 4개의 접촉 여부 판정 → 물리(중력·바닥 충돌)로 최적화 → 바닥 뚫림·미끄러짐·떨림 제거 | 실시간 |

## 2. 공통 구조 (거의 모든 프로그램이 이 순서)

```
① 사람 찾기·추적 → ② 관절/몸 추정 → ③ 카메라·바닥(중력) 기준 잡기 → ④ 후처리 → ⑤ 캐릭터에 입히기·내보내기
                                                         이상치 제거 → 보간 → 필터 → 뼈 길이 고정 → 접촉 보정
```

## 3. 내 후처리와 비교

| 단계 | 기존 프로그램 | 내 후처리 (postprocess.py, 조사 시점) | 판단 |
|---|---|---|---|
| ① 사람 추적 | YOLO·SAM으로 사람 선택 | MediaPipe가 알아서 1명 | 과제 범위 밖 (영상을 1인 영상으로 고름) |
| ② 관절 추정 | SMPL 몸 모델(GPU) | MediaPipe 33관절 | 과제 조건이 MediaPipe → 유지 |
| ③ 카메라 | 고정이면 생략(GVHMR `-s`), 움직이면 SLAM(사람을 가리고) | 고정 가정 | 추가 후보: 배경 homography (TRAM의 '사람 가리고 배경으로 카메라 추정'을 단순화) |
| ③ 바닥·중력 | GVHMR 중력 좌표계 | `level`: 서 있을 때 발→엉덩이 = 위쪽 | 같은 아이디어 |
| ④ 이상치 제거 | Pose2Sim Hampel, FreeMoCap 속도 게이트 | 없음 | 추가 후보 (튀는 값이 Butterworth에 번짐) |
| ④ 보간 | FreeMoCap 선형 보간 | 선형 보간 | 같음 |
| ④ 필터 | Butterworth 6Hz 앞뒤 2번 (FreeMoCap, Pose2Sim 기본값) | Butterworth 6Hz 앞뒤 2번 | 같음. 두 문서 모두 "점프·펀치처럼 빠른 동작은 6Hz면 뭉개지니 올려라" → 동작별 cutoff 실험 후보 |
| ④ 뼈 길이 | FreeMoCap: 중앙값 길이, 루트에서 바깥쪽으로 방향 유지 | 같은 방식 | 근거 확보 |
| ④ 접촉 | PhysCap 발끝·뒤꿈치 4개 플래그, WHAM/GVHMR 접촉·정지 예측, RGB MoCap 접촉 편집 후 보정 | 2D 화면으로 접촉 판정 + 공중 높이 복원 / 발 고정(foot lock) 없음 | 추가 후보 (P7 발 미끄러짐) |
| ⑤ 내보내기 | 리타깃, FBX/BVH | Unity CSV(관절 좌표) | 보너스: Unity 영상 |

## 4. 추가할 순서 (각각 ablation 표에 한 줄씩 추가)
1. 이상치 제거 (Hampel): 필터 앞에 넣음. 지표: 떨림, 튀는 프레임 수. 구현 작음.
2. 발 고정 (foot lock): 접촉 중인 발의 수평 위치를 고정. 지표: 접촉 중 발 수평 속도(미끄러짐).
3. 카메라 움직임 보정: 사람을 가린 배경 특징점 → homography → 2D 좌표 안정화 → 높이 복원 다시 동작. 지표: 움직이는 카메라 영상에서 점프 높이.

## 이후 한 것
1번(Hampel)과 2번(발 고정)은 2026-11-24에 구현해 ablation 표의 A4, A7 줄이 됐다. 3번(카메라 움직임 보정)은 고정 카메라 영상만 써서 하지 않았다.

## 출처
- RGB MoCap: https://github.com/toyxyz/toyxyz_RGBMocap
- FreeMoCap 후처리: https://docs.freemocap.org/skellyforge/post-processing , https://docs.freemocap.org/build/pipeline
- Pose2Sim: https://github.com/perfanalytics/pose2sim
- WHAM: https://openaccess.thecvf.com/content/CVPR2024/papers/Shin_WHAM_Reconstructing_World-grounded_Humans_with_Accurate_3D_Motion_CVPR_2024_paper.pdf
- GVHMR: https://github.com/zju3dv/GVHMR
- TRAM: https://github.com/yufu-wang/tram
- PhysCap: https://arxiv.org/abs/2008.08880
