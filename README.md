# Motion Data Post-Processing (AI & ML 11주차 과제)

MediaPipe BlazePose로 영상에서 뽑은 3D 관절 좌표의 품질을 후처리로 개선하는 과제.
과제 설명·분석·계획은 [CLAUDE.md](CLAUDE.md).

```
provided/          교수님 제공 코드 원본 (수정하지 않음)
  scripts/p1_create_raw_keypoints.py   유튜브 영상 → 관절 좌표 npz
  scripts/p1_2_post_processing.py      높이 보정 후처리 (이 과제에서 개선할 파일)
  utils/viser_test.py                  3D 뼈대 시각화 (브라우저 http://localhost:4242)
scripts/           내가 고친/새로 만든 코드
  extract.py         영상 → 3D world 좌표 + 2D 화면 좌표 (data/videos/ → data/raw_keypoints/)
  postprocess.py     후처리 (p1_2 개선판): 보간 → 튀는 값 제거 → 떨림 제거 → 뼈 길이 고정 → 기울기 보정
                     → 디딘 발 고정 → 발 접촉 기반 높이  (제공 코드는 provided/에서 그대로 불러와 비교 기준으로 씀)
  ablation.py        한 단계씩 켜는 before/after 실험 → results/<이름>/ablation.md, ablation_paper.md(논문 정의 지표), .png
  metrics_paper.py   논문 지표 (WHAM jerk·foot sliding, GMD skating ratio, accel error, PA-MPJPE)
  filter_compare.py  떨림 필터 비교: Butterworth ↔ One Euro → results/<이름>/filter_compare.md
  report_figs.py     PPT용 그림,  make_ppt.py  템플릿(report/template.pptx) 채우기
docs/mocap_survey.md 기존 mocap 프로그램(RGB MoCap, FreeMoCap, Pose2Sim, WHAM, GVHMR 등) 구조 조사
  evaluate.py        제공 코드 vs 내 결과 비교: 지표(metrics.json), 그래프, 비교 영상(compare.mp4)
  viser_compare.py   raw / 제공 코드 / 내 결과를 Viser로 나란히 재생 (http://localhost:8080)
  synthetic.py       정답을 아는 가짜 점프 데이터 (방법 검증용)
data/              관절 데이터 (git에 안 올림)
results/           전·후 비교 수치와 그림
```

관련 저장소: 파이널 프로젝트 [ActionRecognition-Final](https://github.com/5undura/ActionRecognition-Final)

## 실행
```bash
cd scripts && PY=../../.venv/bin/python
$PY extract.py                 # data/videos/*.mp4 → 관절 좌표
$PY postprocess.py             # 후처리 (단계 끄기: --no-outlier --no-smooth --no-bones --no-level --no-footlock --no-flight)
                               # 선택: --filter oneeuro, --ballistic, --height-m 1.70
$PY extract.py --no-mp-smooth  # MediaPipe 내부 스무딩 끈 추출 (<이름>_nosmooth.npz, 보너스 비교용)
$PY evaluate.py                # 비교 지표·그림·영상 → results/<영상이름>/
$PY viser_compare.py <영상이름>   # 3D로 나란히 보기
$PY ablation.py <영상이름> && $PY report_figs.py <영상이름> && $PY make_ppt.py <영상이름>   # 보고서
```

## 영상 찍는 법 (점프 테스트)
- **카메라 고정** (삼각대나 물건에 기대기). 손으로 들면 화면 기준 높이 측정이 틀어짐
- **정면**에서, **머리 위 여유 + 발끝까지** 전신이 다 나오게 (점프하면 위로 올라가니 위쪽 여유를 넉넉히)
- 내용: 가만히 서기 2초 → 스쿼트 1~2번 → 서기 → **제자리 점프 3~5번** (점프 사이 1초 쉬기) → 서기
- 10~20초, 밝은 곳, 30fps 이상 (60fps면 더 좋음)
- 파일을 `data/videos/`에 넣기 (예: `jump1.mp4`). 아이폰 .mov도 됨
