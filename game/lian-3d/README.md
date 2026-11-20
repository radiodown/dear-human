# 리안 · 원화 기반 3D

[게임 미리보기에서 열기](http://127.0.0.1:4173/lian-3d/index.html) · [전시용 모델 다운로드](lian.glb)

리안의 채택 일러스트와 네 방향 설정화를 바탕으로 만든 맨손 중립 자세의 3D 모델이다. GLB에 신체, 얼굴, 두 갈래 망토, 안쪽 옷자락과 텍스처가 들어 있다. 뷰어는 전신과 상반신을 360°로 보여 준다.

![리안 전신과 원화 자료를 표시한 뷰어](preview.webp)

## 독립 실행

이 디렉터리에서 아래 명령을 실행하고 [로컬 뷰어](http://127.0.0.1:4175/index.html)를 연다. 폴더를 다른 위치로 복사해도 같은 방법으로 실행할 수 있다. 브라우저에 필요한 파일은 모두 폴더 안에 있다.

```powershell
python -m http.server 4175 --bind 127.0.0.1
```

프로젝트의 샘플 서버를 사용할 때는 리안 페이지의 **3D 모델 → 원화 기반 3D 보기**로 들어간다.

## 조작

| 조작 | 기능 |
|---|---|
| 드래그 또는 캔버스에 포커스를 둔 채 방향키 | 모델 둘레 회전, 위아래 시점 조절 |
| 휠, 두 손가락 핀치, + / − 버튼 | 확대와 축소 |
| Shift + 드래그, 두 손가락을 함께 위아래로 이동 | 관찰 높이 조절 |
| 전신 / 상반신 | 전신 비례 또는 얼굴과 흉갑 관찰 |
| 자동 회전, 시점 초기화 | 턴테이블 재생과 정지, 기본 사선 시점 복귀 |
| 참고 일러스트 | 채택 원화와 네 방향 설정화 열람. Esc로 닫기 |

## 모델 제작

- 몸체는 [리안의 기존 GLB](../../art/characters/clone_01/motion/glb_model_001/source/version04.glb)의 메시와 대기 자세를 사용했다. 정면 설정화에 맞춰 다리 간격을 조정하고 양쪽 부츠의 밑창을 바닥에 맞췄다.
- 얼굴은 [채택 원화](../../art/characters/clone_01/concepts/reference_003_3d/source/appearance.png)의 눈·코·입을 기존 얼굴 곡면에 맞춰 입혔다. 앞머리와 옆얼굴에는 기존 입체 형상과 질감을 사용한다.
- 망토는 [앞뒤좌우 설정화](../../art/characters/clone_01/concepts/turnaround_001/README.md)의 어깨 부착점과 옆선, 갈라지는 단을 참고해 두 장의 입체 천으로 만들었다. 정면 설정화의 독수리 자수를 망토 앞뒤 굴곡에 배치했다. 체형을 관찰하기 위해 설정화의 맨손 자세를 택했다.
- 정적 GLB 한 벌은 36,701개 삼각형이다. 브라우저에서는 로컬 Three.js r187로 조명과 카메라를 적용한다. 바닥의 부드러운 그림자는 완성 메시를 바닥면에 투영해 구웠다.

## 재생성

저장소 루트에서 Python, NumPy, Pillow로 모델과 뷰어 이미지를 다시 만들 수 있다. 원본 GLB와 일러스트는 입력으로 읽는다. 천의 미세 질감은 고정 시드 47을 사용한다. 외부 생성 API 호출과 유료 제작 비용은 0이다.

```powershell
python game/lian-3d/source/build_model.py
```

배포용 렌더러는 게임에 포함된 Three.js와 GLTFLoader에서 번들했다. 번들이 필요할 때만 저장소 루트에서 아래 명령을 실행한다. 라이선스는 [runtime/LICENSE](runtime/LICENSE)에 있다.

```powershell
npx --yes esbuild@0.25.12 game/lian-3d/source/three-entry.js --bundle --format=esm --minify --legal-comments=eof --outfile=game/lian-3d/runtime/three.js
```
