# 모바일 선언적 상태 흐름과 실행 경계

**화면 상태는 입력 스트림에서 선언적으로 파생하고, 저장과 삭제와 로그아웃 같은 변경은 명시적인 `suspend` 명령으로 실행합니다.** 이 문서는 [공통 설계 원칙](../../principles/README.md)의 `P-01`(단일 진실 공급원과 단방향 상태 파생)과 `P-02`(수명, 취소, 타이밍의 구조화)를 모바일 저장소, ViewModel, UI 계층에 적용하는 기준입니다.

![모바일 선언적 읽기 스트림과 명시적 명령 경계](images/mobile-state-and-effects-flow.png)

## 1. 관찰 수명과 계정 격리

**원본 조회는 콜드 Flow로 선언해 수집 수명에 연결하고, 앱 화면과 홈 위젯처럼 여러 소비자가 공유하는 구독 하나만 조립 경계의 앱 스코프에서 `stateIn`으로 시작합니다.**

| 구성요소 | 역할 |
| --- | --- |
| `ready: StateFlow<Boolean>` | 앱 의존성 조립이 끝난 뒤 `true`를 발행해 생성자 실행 중 미완성 객체 참조를 차단하는 시작 신호 |
| `sessions.flatMapLatest` | 계정이 바뀌거나 로그아웃하면 이전 계정 관찰을 취소하고 정리가 끝난 뒤 새 계정 관찰을 시작하는 연산자 |
| `sharedItems: StateFlow` | 여러 소비자가 하나의 원본 구독을 공유하도록 앱 조립 경계 한곳에서 선언한 핫 상태 |

```kotlin
// 1) 조회 유스케이스: 호출만으로는 구독하지 않는 콜드 Flow
fun observeAccountItems(
    ready: StateFlow<Boolean>,
    sessions: Flow<SessionState>,
    observeByAccount: (accountId: String) -> Flow<List<Item>>,
): Flow<ItemsState> {
    return ready
        .filter { it }
        .take(1)
        .flatMapLatest { sessions }
        .flatMapLatest { session ->
            when (session) {
                SessionState.SignedOut -> flowOf(ItemsState.SignedOut)
                is SessionState.Authenticated -> observeByAccount(session.accountId)
                    .map { items -> ItemsState.Ready(accountId = session.accountId, items = items) }
            }
        }
}

// 2) 앱 조립 경계 한곳: 여러 소비자가 공유할 때만 stateIn으로 수명을 앱 스코프에 연결함
val sharedItems: StateFlow<ItemsState> = observeAccountItems(
    ready = appGraphReady,
    sessions = sessionRepository.sessions,
    observeByAccount = itemRepository::observeByAccount,
).stateIn(appScope, SharingStarted.Eagerly, ItemsState.Loading)
```

- **조회 유스케이스는 콜드 Flow로 반환함**<br>함수를 호출한 것만으로는 구독이 시작되지 않으며, 수집이 취소되면 해당 관찰과 자식 작업의 정리가 완료됩니다.
- **계정 전환은 이전 관찰의 정리가 끝난 뒤 새 관찰을 시작함**<br>로그아웃, 재인증, 계정 불일치 상태에서 이전 계정의 데이터가 화면이나 위젯에 표시되지 않게 각 조회 결과의 소유 계정 ID를 확인합니다.
- **여러 소비자가 공유하는 구독은 조립 경계 한곳에서 `stateIn`으로 선언함**<br>별도의 `start()` 메서드와 빈 수집 `Job`을 두지 않으며, 소유 스코프가 취소되면 원본 관찰도 취소되고 자원이 해제됩니다.
- **화면 수집 수명과 앱 공유 구독 수명을 구분함**<br>특정 화면에서만 쓰는 상태는 ViewModel에서 `SharingStarted.WhileSubscribed`로 관리하고, 앱 전역에서 공유해야 하는 상태만 앱 스코프에 둡니다.
- **앱 조립이 끝난 뒤 공유 구독을 시작함**<br>생성자에서 바로 `stateIn`이 실행되어 초기화 전 객체를 참조하지 않도록 `ready` 신호가 `true`가 된 뒤 세션 관찰을 시작합니다.
- **`StateFlow`에 누락할 수 없는 사건을 넣지 않음**<br>최신 상태만 유지하고 중간값을 합치는 `StateFlow`는 일회성 명령 실행이나 결과 추적에 쓰지 않습니다([이펙티브 코루틴 플로우 항목 11](../kotlin/000-effective-coroutines-flow.md#항목-11-상태는-stateflow-사건은-채널이나-sharedflow로-냅니다)).

## 2. 화면 내부 편집 상태와 상호작용

**편집 화면 내부의 상태도 단일 초안(`draft`) 하나를 진실 공급원으로 두고, 취소 복원이 필요하면 편집 시작 시점의 불변 스냅샷(`initialSnapshot`)만 따로 보관합니다.**

- **미리보기 사본을 따로 두고 필드 전환마다 수동 동기화하지 않음**<br>화면 표시 값, 유효성 오류, 저장 버튼 활성화 여부를 모두 하나의 `draft`에서 계산해 편집 영역과 요약 영역이 항상 같은 값을 표시하게 합니다.
- **상호작용이 잦은 UI에 완료 플래그나 수동 `scope.launch`를 추가하지 않음**<br>휠, 스크롤, 애니메이션 컴포넌트는 값 변경 콜백을 상위로 전달하고, 상위 상태가 바뀔 때 `LaunchedEffect` 같은 선언적 수명으로 스크롤이나 애니메이션 위치를 동기화합니다.

## 3. 명령형 코드의 경계

**저장, 삭제, 로그인, 로그아웃, 명시적 새로고침은 콜드 Flow의 부수효과가 아니라 명시적인 `suspend` 명령 함수로 호출합니다.**

| 구성요소 | 역할 |
| --- | --- |
| `EditDraftState` | 단일 초안(`draft`)과 변경 여부 비교용 `initialSnapshot`만 보관하는 화면 편집 상태 |
| `SaveItemCommand` | 재시도 중복 방지 키(`Idempotency-Key`)와 요청 시점 계정 ID(`accountId`)를 함께 담은 쓰기 입력 |
| `ItemCommandBoundary.save` | 현재 계정 일치 여부를 확인한 뒤 저장을 실행하고, 응답 유실 시 같은 키로 결과를 재조회하는 `suspend` 경계 |

```kotlin
data class EditDraftState(
    val initialSnapshot: ItemDraft,
    val draft: ItemDraft,
) {
    val hasChanges: Boolean
        get() = draft != initialSnapshot
    val canSave: Boolean
        get() = hasChanges && draft.title.isNotBlank()
}

data class SaveItemCommand(
    val idempotencyKey: String,
    val accountId: String,
    val draft: ItemDraft,
)

class ItemCommandBoundary(
    private val currentAccountId: () -> String?,
    private val remoteStore: ItemRemoteStore,
    private val localStore: ItemLocalStore,
) {
    suspend fun save(command: SaveItemCommand): SaveResult {
        if (currentAccountId() != command.accountId) {
            return SaveResult.AccountChanged
        }
        return when (val response = remoteStore.save(command)) {
            is RemoteSaveResponse.Applied -> {
                localStore.upsert(command.accountId, response.saved)
                SaveResult.Applied(response.saved.id)
            }
            RemoteSaveResponse.UncertainOutcome -> {
                // 응답이 유실되면 같은 Idempotency-Key로 적용 여부를 다시 확인한다.
                remoteStore.findReceipt(command.accountId, command.idempotencyKey)
            }
        }
    }
}
```

- **읽기 스트림의 수집 부수효과에 쓰기 동작을 숨기지 않음**<br>화면 회전이나 재수집 시 같은 쓰기 요청이 반복 실행될 수 있으므로, 변경 요청은 사용자 확인 동작에서 명시적인 `suspend` 명령이나 4절의 단발 실행 Flow로만 시작합니다.
- **명령 경계에서 멱등성 키, 계정 일치, 불명확한 결과 재조회를 보장함**<br>요청이 시작된 계정 ID가 현재 활성 계정과 다르면 결과를 적용하지 않고, 네트워크 응답이 유실되면 같은 `Idempotency-Key`로 저장 결과를 다시 확인합니다.
- **쓰기 결과는 UI 사본을 직접 고치지 않고 원본 저장소를 갱신함**<br>원본 저장소가 바뀌면 1절의 읽기 스트림이 새 상태를 자동으로 발행합니다.

## 4. 단일 화면 유한 실행 흐름과 동시성 선택 사다리

**동시성 제어는 화면 스코프 콜드 `Flow`에서 시작하고, 아래 단계로 해결되지 않을 때만 다음 단계로 올라갑니다.** 상태 최소화 기준과 추상화 감량 원칙은 [단순화와 상태 설계 지침](../design/000-simplification-and-state.md)을 따릅니다.

| 단계 | 적용 상황 | 기본 구조 |
| --- | --- | --- |
| 1단계(기본값) | 이탈 시 취소해도 되는 단일 화면 유한 작업 | 콜드 `Flow` 수집, `viewModelScope`, 메인 스레드 `Idle` 가드 |
| 2단계 | 겹치는 연속 입력의 순서 보장이나 이전 작업 취소 | `collectLatest`, `flatMapLatest`, `flatMapConcat`, `conflate` |
| 3단계 | 화면 이탈과 앱 재시작을 넘어 생존해야 하는 전역 작업 | 근거가 입증된 경우에만 `appScope`와 영속 저장소 |

```kotlin
// 도메인 흐름: 수집이 곧 실행이고, 수집이 취소되면 재인증과 제출도 함께 취소됨
fun withdraw(
    account: AccountId,
    reauthenticate: suspend () -> Proof,
    submit: suspend (AccountId, Proof) -> WithdrawalResult,
    clearSession: suspend () -> Unit,
): Flow<WithdrawalState> = flow {
    emit(WithdrawalState.Submitting)
    when (val result = submit(account, reauthenticate())) {
        WithdrawalResult.Completed -> {
            clearSession()
            emit(WithdrawalState.Done)
        }
        is WithdrawalResult.Failed -> emit(WithdrawalState.Idle(failed = result.reason))
    }
}

// ViewModel: 화면 폼 상태, 중복 입력 방지, viewModelScope 수명만 담당함
fun submit(account: AccountId?, proofInput: ProofInput) {
    if (account == null || withdrawalState.value !is WithdrawalState.Idle || !form.value.consent) return
    withdrawalState.value = WithdrawalState.Submitting
    viewModelScope.launch {
        source.withdraw(account, proofInput).collect { next ->
            withdrawalState.value = next
        }
    }
}
```

- **단일 화면 유한 작업에는 `Channel`, `SharedFlow`, 커스텀 실행기를 두지 않음**<br>메인 스레드에서 진입하는 제출 동작은 `Idle` 상태를 확인한 직후 `Submitting`으로 전이하고 `viewModelScope.launch` 안에서 콜드 `Flow`를 수집하는 구조로 중복 실행과 화면 이탈 취소를 함께 해결합니다.
- **ViewModel과 도메인 흐름의 책임을 분리함**<br>입력 폼, 동의 여부, 중복 탭 방지, `combine`과 `SharingStarted.WhileSubscribed` 조합은 ViewModel이 맡고, 도메인 흐름은 재인증과 제출과 정리 같은 순수 절차만 맡습니다.
- **커스텀 실행기 도입 전 단계 비교를 수행함**<br>1단계나 2단계로 풀 수 있는 작업에 별도 큐나 앱 전역 데몬을 두지 않으며, 3단계로 올릴 때는 화면 이탈 뒤에도 반드시 완료되어야 하는 사용자 근거를 먼저 확인합니다.

## 5. 장기 실행 흐름과 동시성 정책

**푸시 등록 동기화나 로컬 알림 스케줄러 같은 장기 실행 작업은 `CoroutineScope`를 주입받는 실행기 객체 대신 콜드 `Flow`로 선언하고, 앱 조립 경계 한곳의 수집(`collect` 또는 `stateIn`)이 시작과 취소를 제어합니다.**

- **생성 시점에 백그라운드 코루틴을 시작하지 않음**<br>입력 스트림과 설정을 받아 콜드 `Flow`를 반환하면, 앱 루트 조립기가 의존성 조립을 마친 뒤 수집을 시작하고 세션 전환은 상위 `flatMapLatest`가 이전 수집을 정리한 뒤 새 구독을 시작하는 구조로 처리합니다.
- **동시 요청 겹침 정책과 코루틴 규범은 Kotlin 공통 가이드를 따름**<br>취소 후 전환(`flatMapLatest`), 직렬 실행(`Channel`), 단일 실행 합류(`SingleFlight`), 좁은 `Mutex` 허용 기준은 [이펙티브 코루틴 플로우 항목 7](../kotlin/000-effective-coroutines-flow.md#항목-7-동시-입력은-하나의-이벤트-흐름으로-합치고-mutex-대신-동시성-의도를-구조로-표현합니다)을 따릅니다.
- **신규 `Mutex`와 `suspend` 문맥 `runCatching` 차단은 정적 분석 기준을 따름**<br>detekt `ForbiddenImport` 예외 경계는 [Kotlin 정적 분석 기준](../kotlin/100-static-analysis.md)을 따릅니다.

## 6. 화면 요청 정책과 취소 경계

**새로 시작한 조회만 화면에 결과를 반영하고, 페이지 추가와 쓰기는 같은 작업이 진행 중이면 중복 실행을 차단합니다.**

![모바일 코루틴 취소 계약과 경계 책임](../../images/mobile-cancellation-boundary.png)

| 요청 종류 | 중복 요청 처리 정책 |
| --- | --- |
| 첫 페이지 조회, 필터나 탭 전환 뒤 새로고침 | 진행 중인 이전 조회를 취소하고 새 조회로 교체 |
| 페이지 추가(무한 스크롤), 주기 조회 | 같은 작업이 진행 중이면 추가 요청 무시 |
| 쓰기와 결과 확인 | 명시적으로 실행하고 이전 작업의 결과 확인이 끝나기 전까지 새 쓰기 차단 |

- **요청 교체 종료와 호출자 스코프 취소를 구분함**<br>새 검색어나 탭 전환으로 이전 조회가 교체된 종료와 화면 이탈로 인한 호출자 스코프 취소(`CancellationException`)를 작업 실행 경계에서 분리해 처리합니다.
- **하위 경계가 취소 계약을 복원하므로 ViewModel에 방어 `ensureActive()`를 추가하지 않음**<br>하위 네트워크와 콜백 경계가 취소 시 `CancellationException`을 복원해 전파하고, ViewModel은 읽기 전용 `StateFlow`만 공개하며 `Route`(ViewModel을 연결해 상태와 콜백을 화면 UI에 넘기는 진입 뷰)가 생명주기에 맞춰 구독합니다.

## 7. 검증 계약

**아래 다섯 가지 계약은 도메인과 공유 Repository 단위 테스트에서 검증하며, 기기 백그라운드 실행이나 실제 서버 연동의 수락 검증을 대신하지 않습니다.**

- **지연 구독 검증**<br>조회 Flow를 반환받기만 해서는 원본 저장소 관찰을 시작하지 않습니다.
- **계정 전환 정리 순서 검증**<br>계정이 바뀌면 이전 관찰의 지연된 정리(`finally`, `awaitClose`)가 끝난 뒤 새 계정 관찰을 시작합니다.
- **취소와 재수집 검증**<br>수집 취소가 완료되면 기존 리스너와 자식 작업이 모두 해제되고, 다시 수집하면 새 관찰을 시작합니다.
- **공유 구독 단일화 검증**<br>앱 화면과 홈 위젯 같은 여러 소비자가 원본 구독 하나를 공유하고, 소유 스코프를 취소하면 원본 구독도 취소됩니다.
- **계정 격리 검증**<br>계정 불일치, 로그아웃, 재인증 상태에서는 이전 계정의 데이터가 어떤 소비자에게도 전달되지 않습니다.
