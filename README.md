# Motion Data Post-Processing (AI & ML 11주차 과제)

MediaPipe BlazePose로 영상에서 뽑은 3D 관절 좌표의 품질을 후처리로 개선하는 과제.
과제 설명·분석·계획은 [CLAUDE.md](CLAUDE.md).

```
provided/          교수님 제공 코드 원본 (수정하지 않음)
  scripts/p1_create_raw_keypoints.py   유튜브 영상 → 관절 좌표 npz
  scripts/p1_2_post_processing.py      높이 보정 후처리 (이 과제에서 개선할 파일)
  utils/viser_test.py                  3D 뼈대 시각화 (브라우저 http://localhost:4242)
scripts/           내가 고친/새로 만든 코드
data/              관절 데이터 (git에 안 올림)
results/           전·후 비교 수치와 그림
```

관련 저장소: 파이널 프로젝트 [ActionRecognition-Final](https://github.com/5undura/ActionRecognition-Final)
