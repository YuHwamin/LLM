## [ 구조 ]

#### 1. app
- API 정의

#### 2. orchestrator
* llm, tools 초기화
* llm와 tools를 주입하여 planner, executor, answer generator 초기화
* app의 처리 요청을 받아 plan 생성, plan 실행, 답변 생성 순으로 호출하여 답변 생성

#### 3. planner
* LLM을 이용하여 분리를 포함한, DAG 형태의 마스터 플랜 생성
* tools의 카테고리로 제한된 semantic task 단위로 노드 정의
* replan 기능 포함

#### 4. executor
* planner에서 생성된 DAG 플랜을 받아 의존성에 맞춰 실행
* 각 노드 전에는 LLM을 이용한 thinking 단계를 두어 다음을 수행
	* semantic task -> tool 매핑
	* 앞 노드의 출력값 분석 -> 매핑된 tool의 입력값으로 정제
	* 앞 노드의 출력값 분석 -> replan 결정

#### 5. answer generator
* LLM을 이용하여 executor의 실행 결과를 받아 사용자에게 반환할 수 있는 형태의 응답 생성


# [ 핵심 아이디어 ]
#### 1. semantic task -> tool mapping
1) 가장 기본적인 형태인 planner에게 모든 tool의 명세를 입력하여 plan을 생성하도록 하는 것을 고민했지만, 토큰 낭비가 심하며 LLM이 모든 tool을 이해해야 하므로 좋은 퀄리티의 plan을 생성하는 것은 무리라고 판단
2) planner는 tool에 대해 모르는 상태에서 semantic task의 DAG plan을 생성하는 것으로 방향 선회을 선회했으나 executor에서 semantic task에 맞는 tool을 판단하고 선택해야 하는 과정이 남음
3) semantic task 특성상 사전 정의가 없고, 같은 의미를 가진 task라도 LLM이 어떻게 표현할지 예측이 안됨. 따라서 semantic task -> tool mapping은 LLM이 수행해야 한다고 판단 
4) 하지만 결국 LLM에게 적합한 tool을 찾게 하려면 모든 tool의 명세를 이해시켜야 한다는 것은 첫 번째 단계와 같으며, 심지어 semantic task를 수행하기 위한 적합한 tool이 없을 경우 tool을 찾지 못하거나 엉뚱한 tool을 실행할 가능성도 있음
5) 따라서 우선 semantic task의 범위를 사전 정의하되 이를 tool의 카테고리로 한정하는 방식을 채택. 이에 따라 mapping에서 semantic task 카테고리에 포함된 tool들의 명세만 입력할 수 있으므로 토큰 낭비와 LLM이 이해 해야하는 tool의 가짓수를 줄이고 현재 구현된 toolset으로는 처리하지 못할 semantic task가 나올 것을 방지함으로써 안정적인 mapping이 가능해질 것으로 기대

#### 2. executor thinking
executor는 semantic task -> tool mapping을 수행해야 하므로 LLM을 이용한 사고 과정이 필수적으로 들어가야 함. 뿐만 아니라 executor는 LLM을 이용하여 두 가지 사고를 처리해야 함
1) 툴 간의 입출력 sync: planner가 생성한 plan은 비교, 판단, 필터링 등 LLM Reasoning을 포함한 다양한 tool들이 서로 의존성을 갖고 연결된 것이라고 볼 수 있는데 모든 tool의 모든 의존성 경우의 수를 고려하며 입출력 sync를 하는 것은 불가능하다고 판단. 결국 앞 step tool의 결과를 LLM이 분석하고 뒷 step의 입력으로 정제하는 과정이 필요
2) replan 판단: 예를 들어 "여행 일정에 맞춰 해당 지역의 XX 박물관 투어를 계획해줘" 라는 질문을 받았다면 planner는 "XX 박물관 검색 -> 박물관 투어 계획" 정도의 plan을 세울 수 있으나, 만약 해당 기간 동안 박물관이 닫기로 예정되어 있다면, replan이 불가피함. 이러한 판단을 "박물관 투어 계획"의 앞단에서 이전 step인 "XX 박물관 검색"의 결과를 분석하는 과정에서 수행
위와 같은 이유로 executor는 매 step마다 앞 부분에 LLM thinking 부분을 두어 입출력 sync와 replan 판단을 하도록 설계함. 그러면서 semantic task -> tool mapping도 최초 한 번 수행으로 모든 tool을 찾는 것에서 매 step에서 이번에 사용할 tool을 찾도록 변경