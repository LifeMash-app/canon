# 모바일 선언적 상태 흐름과 실행 경계

**화면 상태는 입력 스트림에서 선언적으로 파생하고, 사용자 실행 작업은 화면 스코프와 가장 단순한 동시성 단계로 표현합니다.** 이 문서는 [공통 설계 원칙](../../principles/README.md)의 `P-01`(단일 진실 공급원과 단방향 상태 파생)과 `P-02`(수명, 취소, 타이밍의 구조화)를 모바일 저장소, ViewModel, UI 계층에 적용하는 기준입니다.

## 1. 상태 파생과 관찰 수명

**원본 조회는 콜드 `Flow`로 선언해 수집 수명에 연결하고, 화면 상태 파생과 계정 격리는 ViewModel에서 `flatMapLatest`와 `combine`으로 선언합니다.**

| 구성요소 | 역할 |
| --- | --- |
| `sessions.flatMapLatest` | 계정 전환이나 로그아웃 시 이전 관찰을 정리한 뒤 새 계정 관찰을 시작 |
| `combine` | 외부 읽기 스트림과 화면 필터 같은 로컬 입력을 하나의 UI 상태로 파생 |
| ViewModel `WhileSubscribed` | 단일 화면 상태를 화면 구독 수명에 맞춰 유지하고 이탈 시 정리 |
| 조립 경계 `stateIn` | 화면과 위젯처럼 여러 소비자가 하나의 원본 구독을 공유할 때만 사용 |

```kotlin
interface ItemRepository {
    fun getItems(accountId: AccountId): Flow<List<Item>>
}

class ItemsViewModel(
    sessionRepository: SessionRepository,
    itemRepository: ItemRepository,
) : ViewModel() {
    private val filter = MutableStateFlow(ItemFilter.ALL)

    val uiState: StateFlow<ItemsUiState> = sessionRepository.sessions
        .flatMapLatest { session ->
            when (session) {
                SessionState.SignedOut -> flowOf(emptyList())
                is SessionState.Authenticated -> itemRepository.getItems(session.accountId)
            }
        }
        .combine(filter) { items, currentFilter ->
            ItemsUiState(
                items = currentFilter.apply(items),
                filter = currentFilter,
            )
        }
        .stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = ItemsUiState(),
        )
}
```

- **조회 스트림은 콜드 `Flow`로 반환함**<br>함수를 호출한 것만으로는 구독이 시작되지 않으며, 수집이 취소되면 해당 관찰과 자식 작업의 정리가 완료됩니다.
- **초기화 순서 문제를 `ready` 플래그로 덮지 않음**<br>생성자 안에서 `stateIn`이나 `launch`를 시작하지 않고, 필요한 의존성을 모두 조립한 뒤 바깥 조립 경계에서 구독을 시작합니다.
- **계정 전환은 이전 관찰의 정리가 끝난 뒤 새 관찰을 시작함**<br>로그아웃, 재인증, 계정 불일치 상태에서 이전 계정의 데이터가 화면이나 위젯에 표시되지 않게 각 조회 결과의 소유 계정 ID를 확인합니다. 같은 계정의 재로그인도 세션 식별자나 시도 토큰으로 구분해 종료된 시도의 늦은 결과가 현재 상태에 반영되지 않게 합니다.
- **화면 상태와 공유 구독의 수명을 구분함**<br>특정 화면에서만 쓰는 외부 읽기 스트림은 ViewModel에서 `SharingStarted.WhileSubscribed`로 관리하고, 앱 화면과 홈 위젯처럼 여러 소비자가 공유해야 하는 구독만 앱 루트 조립 경계의 `stateIn` 한곳에 둡니다. 포커스, 스크롤, 애니메이션처럼 화면 표현에만 필요한 값은 UI에 둡니다.
- **읽기 스트림의 수집 부수효과에 쓰기 동작을 숨기지 않음**<br>화면 회전이나 재수집 시 같은 변경 요청이 반복 실행될 수 있으므로, 저장이나 삭제 같은 변경은 사용자 확인 동작에서 명시적으로 시작합니다.
- **`StateFlow`에 누락할 수 없는 사건을 넣지 않음**<br>최신 상태만 유지하고 중간값을 합치는 `StateFlow`는 일회성 사건 전달에 쓰지 않습니다([이펙티브 코루틴 플로우 항목 11](../kotlin/000-effective-coroutines-flow.md#항목-11-상태는-stateflow-사건은-채널이나-sharedflow로-냅니다)).

## 2. 실행 작업과 동시성 선택 사다리

**실행 작업의 동시성 제어는 화면 스코프에서 시작하고, 아래 단계로 해결되지 않을 때만 다음 단계로 올라갑니다.** 상태 최소화 기준과 추상화 감량 원칙은 [단순화와 상태 설계 지침](../design/000-simplification-and-state.md)을 따릅니다.

| 단계 | 적용 상황 | 기본 구조 |
| --- | --- | --- |
| 1단계(기본값) | 이탈 시 취소해도 되는 단일 화면 작업 | 저장소 `suspend` 경계, 단일 `UiState`, `viewModelScope`, 메인 스레드 `Idle` 가드 |
| 2단계 | 겹치는 연속 입력의 순서 보장이나 이전 작업 취소 | `collectLatest`, `flatMapLatest`, `flatMapConcat`, `conflate` |
| 3단계 | 화면 이탈과 앱 재시작을 넘어 생존해야 하는 전역 작업 | 근거가 입증된 경우에만 `appScope` 콜드 `Flow`와 영속 저장소 |

```kotlin
interface AccountRepository {
    suspend fun withdraw(accountId: AccountId, credential: AuthCredential)
}

sealed interface WithdrawalState {
    data class Idle(val failed: WithdrawalFailure? = null) : WithdrawalState
    data object Submitting : WithdrawalState
    data object Done : WithdrawalState
}

data class WithdrawalUiState(
    val withdrawal: WithdrawalState = WithdrawalState.Idle(),
    val consent: Boolean = false,
)

class WithdrawalViewModel(
    private val accountRepository: AccountRepository,
) : ViewModel() {
    private val _uiState = MutableStateFlow(WithdrawalUiState())
    val uiState: StateFlow<WithdrawalUiState> = _uiState.asStateFlow()

    fun submit(accountId: AccountId, credential: AuthCredential) {
        val current = _uiState.value
        val isIdle = current.withdrawal is WithdrawalState.Idle
        if (!isIdle || !current.consent) {
            return
        }

        _uiState.update { state ->
            state.copy(withdrawal = WithdrawalState.Submitting)
        }
        viewModelScope.launch {
            val next = try {
                accountRepository.withdraw(accountId, credential)
                WithdrawalState.Done
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (cause: ApiException) {
                WithdrawalState.Idle(failed = WithdrawalFailure.REJECTED)
            } catch (_: Exception) {
                WithdrawalState.Idle(failed = WithdrawalFailure.NETWORK)
            }
            _uiState.update { state ->
                state.copy(withdrawal = next)
            }
        }
    }
}
```

- **저장소는 데이터 경계만 맡고 화면 상태를 알지 않음**<br>단발 변경은 불필요한 결과 래퍼 없이 `suspend` 함수로 두고, 성공은 정상 반환, 실패는 약속된 공통 예외 계층, 취소는 `CancellationException`으로 전파합니다.
- **하위 계층은 호출 간 워크플로우 상태를 필드에 남기지 않음**<br>저장소, 유스케이스, 서비스, 게이트웨이는 이전 호출의 입력, 결과, 진행 여부를 필드에 보관하지 않으며, 선행 단계의 반환값이나 자격이 필요하면 다음 단계의 필수 인자로 받습니다. 클래스 이름만 바꾸거나 별도 관리 객체로 옮겨도 같은 기준을 적용하되, 영속 저장소 원본이나 명세가 정한 캐시와 호출 간 워크플로우 상태는 구분합니다.
- **ViewModel이 스스로 소유한 화면 상태는 단일 `UiState` 하나에 둠**<br>진행 상태(`Idle`, `Submitting`, `Done`), 입력 폼, 동의 여부는 하나의 `MutableStateFlow`로 관리하고, 외부 읽기 스트림을 결합할 때만 1절처럼 `combine`과 `SharingStarted.WhileSubscribed`를 씁니다.
- **단일 화면 작업에는 `Channel`, `SharedFlow`, 커스텀 실행기를 두지 않음**<br>메인 스레드에서 진입하는 제출 동작은 `Idle` 상태를 확인한 직후 `Submitting`으로 전이하고 `viewModelScope.launch` 안에서 저장소 `suspend` 함수를 호출하는 구조로 중복 실행과 화면 이탈 취소를 함께 해결합니다.
- **취소 예외는 그대로 다시 던지고 일반 실패만 `Idle(failed)`로 회수함**<br>`CancellationException`을 가로채지 않아야 화면 이탈 시 진행 중인 요청이 즉시 취소되고, 네트워크나 인증 실패만 `Idle(failed)`로 돌아가 진행 상태 고착을 막습니다.
- **3단계 장기 실행과 영속 복구는 근거가 있을 때만 도입함**<br>푸시 등록 동기화, 로컬 알림 스케줄러, 오프라인 아웃박스처럼 화면 이탈과 앱 재시작을 넘어 유지되어야 하는 작업에만 `appScope` 콜드 `Flow`와 영속 저장소나 멱등성 재확인을 둡니다. 생성자에서 백그라운드 코루틴을 시작하지 않고 조립 경계 한곳의 수집이 시작과 취소를 제어합니다.
- **세부 코루틴 연산자 계약과 정적 검사 기준은 Kotlin 공통 가이드를 따름**<br>취소 전파, 오류 처리, 채널과 단일 실행 합류 규범은 [이펙티브 코루틴 플로우](../kotlin/000-effective-coroutines-flow.md)를, 정적 분석 기준은 [Kotlin 정적 분석 기준](../kotlin/100-static-analysis.md)을 따릅니다.

## 3. 화면 요청 정책과 취소 경계

**새로 시작한 조회만 화면에 결과를 반영하고, 페이지 추가와 실행 작업은 같은 작업이 진행 중이면 중복 실행을 무시합니다.**

![모바일 코루틴 취소 계약과 경계 책임](../../images/mobile-cancellation-boundary.png)

| 요청 종류 | 중복 요청 처리 정책 |
| --- | --- |
| 첫 페이지 조회, 필터나 탭 전환 뒤 새로고침 | 진행 중인 이전 조회를 취소하고 새 조회로 교체 |
| 페이지 추가(무한 스크롤), 주기 조회 | 같은 작업이 진행 중이면 추가 요청 무시 |
| 단일 화면 실행 작업 | 진행 중 중복 입력 무시, 화면 이탈 시 취소 |
| 앱 전역 영속 동기화 | 근거가 있는 경우에만 `appScope`에서 유지하고 멱등성 키로 재확인 |

- **요청 교체 종료와 호출자 스코프 취소를 구분함**<br>새 검색어나 탭 전환으로 이전 조회가 교체된 종료와 화면 이탈로 인한 호출자 스코프 취소(`CancellationException`)를 작업 실행 경계에서 분리해 처리합니다.
- **하위 경계가 취소 계약을 복원하므로 ViewModel에 방어 `ensureActive()`를 추가하지 않음**<br>하위 네트워크와 콜백 경계가 취소 시 `CancellationException`을 복원해 전파하고, ViewModel은 읽기 전용 `StateFlow`만 공개하며 `Route`(ViewModel을 연결해 상태와 콜백을 화면 UI에 넘기는 진입 뷰)가 생명주기에 맞춰 구독합니다.

## 4. 검증 계약

**아래 아홉 가지 계약은 도메인과 공유 Repository와 ViewModel 단위 테스트에서 검증하며, 기기 백그라운드 실행이나 실제 서버 연동의 수락 검증을 대신하지 않습니다.**

- **지연 구독 검증**<br>조회 `Flow`를 반환받기만 해서는 원본 관찰이나 부수효과를 시작하지 않습니다.
- **계정 전환 정리 순서 검증**<br>계정이 바뀌면 이전 관찰의 지연된 정리(`finally`, `awaitClose`)가 끝난 뒤 새 계정 관찰을 시작합니다.
- **취소와 재수집 검증**<br>수집 취소가 완료되면 기존 리스너와 자식 작업이 모두 해제되고, 다시 수집하면 새 관찰을 시작합니다.
- **공유 구독 단일화 검증**<br>앱 화면과 홈 위젯 같은 여러 소비자가 원본 구독 하나를 공유하고, 소유 스코프를 취소하면 원본 구독도 취소됩니다.
- **계정 격리 검증**<br>계정 불일치, 로그아웃, 재인증 상태에서는 이전 계정의 데이터가 어떤 소비자에게도 전달되지 않습니다.
- **연속 제출 중복 차단 검증**<br>단일 화면 실행 작업이 진행 중이거나 첫 제출 코루틴이 아직 실행되기 전의 연속 호출에서 추가 실행이 일어나지 않음을 검증합니다.
- **화면 이탈 취소와 실패 회수 검증**<br>ViewModel 스코프가 취소되면 진행 중인 실행 작업도 함께 취소되고, 일반 예외 발생 시 진행 상태에 고착되지 않고 `Idle(failed)`로 돌아감을 검증합니다.
- **재로그인과 응답 순서 역전 검증**<br>같은 계정 재로그인이나 응답 순서가 바뀐 두 로그인 시도에서 종료된 시도의 늦은 결과가 현재 세션을 덮어쓰지 않음을 검증합니다.
- **하위 계층 무상태성 검증**<br>정본 저장소나 명세가 정한 캐시를 제외한 워크플로우 실행기에서 같은 입력과 원본으로 새 객체 호출 결과와 기존 객체(또는 저장소를 공유하는 두 실행기) 호출 결과가 같음을 검증합니다.
