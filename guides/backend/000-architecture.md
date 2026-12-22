# 백엔드 아키텍처와 실행 경계

**제품 서버는 단일 실행 서버와 단일 Gradle 프로젝트의 모듈러 모놀리스로 시작하고, 기능 경계는 패키지와 ArchUnit 검사로 나눕니다.** 도메인은 현재 사실과 시각을 입력받아 결정을 반환하고, HTTP 처리, SQL, 외부 호출, 자원 정리는 실행 경계가 수행합니다. 이 문서는 [공통 설계 원칙](../../principles/README.md)의 `P-01`~`P-05`를 Kotlin과 PostgreSQL 서버에 적용하는 기준입니다.

## 1. 구조 선택

**도메인 경계가 확정되기 전에는 단일 Gradle 프로젝트와 기능별 패키지를 쓰고, 기술층 모듈이나 마이크로서비스로 먼저 나누지 않습니다.**

| 선택지 | 판단 | 전환 조건 |
| --- | --- | --- |
| 단일 Gradle 프로젝트와 기능별 패키지 | 기본 구조 | 시작 시점 |
| `app`, `domain`, `postgres` 기술층 모듈 | 쓰지 않음 | 없음 |
| 기능별 Gradle 모듈 | 다음 단계 | 컴파일 격리, 의존성 분리, 소유 팀 분리가 필요할 때 |
| 마이크로서비스 | 첫 구조 제외 | 분산 정합성 계약과 독립 운영 담당을 갖췄을 때 |

- **단일 Gradle 프로젝트와 기능별 패키지로 시작함**<br>확정되지 않은 도메인을 빈 빌드 모듈로 먼저 나누지 않고, 실제 기능 코드와 함께 패키지 경계를 검증합니다.
- **기술층 모듈로 나누지 않음**<br>기술층을 먼저 나누면 여러 기능의 코드가 한 `domain` 모듈과 한 DB 모듈에 모여 기능별 경계가 사라집니다.
- **마이크로서비스는 분산 정합성 계약 없이 도입하지 않음**<br>권한 회수, 탈퇴, 저장을 단일 DB 트랜잭션으로 보장할 수 있을 때 운영 비용과 분산 정합성 문제를 먼저 도입하지 않습니다.
- **모듈 경계는 ArchUnit으로 먼저 검사함**<br>[Spring Modulith](https://docs.spring.io/spring-modulith/reference/fundamentals.html)처럼 기능별 공개 API와 내부 구현을 나누는 모델을 따르되, 별도 runtime 의존성을 추가하기 전에 [ArchUnit](https://www.archunit.org/userguide/html/000_Index.html)으로 패키지 의존 규칙을 검사합니다.

## 2. 물리 구조와 기능 패키지

**HTTP runtime과 DB migration CLI는 실행 파일과 DB 계정을 분리하고, 각 기능은 필요한 하위 패키지만 만듭니다.**

![모듈러 모놀리스 5계층 패키지와 비순환 기능 의존 그래프](images/backend-modular-monolith.png)

```text
src/main/kotlin/com/example/backend/
  Application.kt
  platform/
    security/         # HTTP 보안 설정
    persistence/      # 기술 schema readiness 검사
  features/
    <feature>/
      api/            # 다른 기능이 호출하는 공개 인터페이스와 불변 계약
      application/    # use case, 기능 사이 facade 구현, command 트랜잭션, port
      domain/         # 값, 상태, 순수 정책, 불변 조건
      infrastructure/ # SQL, 영속 매핑, 외부 연동 adapter
      web/            # HTTP controller, 요청과 응답 DTO, 입력 형식 변환
```

| 패키지 | 역할 | 허용하는 참조 대상 |
| --- | --- | --- |
| `api` | 다른 기능이 호출하는 인터페이스와 불변 계약 | 자기 기능의 계약 |
| `application` | use case, command 트랜잭션, port | 자기 `api`, `domain`, port, 허용된 다른 기능의 `api` |
| `domain` | 값, 상태, 순수 정책, 불변 조건 | Kotlin 표준 라이브러리, JDK |
| `infrastructure` | SQL, 영속 매핑, 외부 연동 adapter | 자기 port, `domain`, 허용된 다른 기능의 `api` |
| `web` | HTTP controller, 요청과 응답, 입력 형식 변환 | 자기 `application`, `api` |

- **실제로 필요한 하위 패키지만 생성함**<br>`features.<기능>` 아래에 다섯 개 빈 패키지를 미리 만들지 않습니다.
- **`api`와 `domain`은 프레임워크에 의존하지 않음**<br>`api`는 웹 프레임워크(Ktor, Spring 등), DI, SQL, `platform`과 내부 패키지를 참조하지 않고, `domain`은 프레임워크, HTTP, SQL, 파일, 네트워크, 비동기 실행기를 참조하지 않으며, ArchUnit 테스트로 이를 검사합니다.
- **`web`은 저장소와 다른 기능 내부를 직접 참조하지 않음**<br>ORM entity나 내부 영속 레코드를 외부 HTTP 응답으로 직접 반환하지 않고, HTTP DTO, 기능 사이 API 계약, 저장 레코드, 도메인 모델을 구분합니다.
- **같은 Gradle 모듈 안의 기능 격리는 패키지 검사와 리뷰로 유지함**<br>Kotlin `internal`은 같은 Gradle 모듈 안의 다른 기능 패키지 접근을 막지 않습니다.
- **`platform`에는 도메인을 모르는 기반 코드만 둠**<br>`CommonService`, 공통 repository, 전체 entity 상속 기반, 기능 DTO 모음 패키지를 만들지 않고, 같은 요구가 반복될 때만 공통화합니다.

## 3. 순수 도메인 규칙과 명시적 실행 경계

**분기할 수 있는 상태와 규칙은 순수 함수로 계산하고, 트랜잭션 안에서 순서를 지켜야 하는 DB 변경과 외부 호출은 실행 경계에서 명시적으로 수행합니다.**

![백엔드 순수 도메인 정책과 명시적 실행 경계](../../images/backend-state-and-effects.png)

아래 코드는 세션 만료 판정(순수 도메인)과 DB 폐기 기록 커밋(트랜잭션 실행 경계)을 분리한 예입니다.

| 타입과 함수 | 계층 | 역할 |
| --- | --- | --- |
| `SessionFact` | `domain` | DB에서 행 잠금으로 읽은 세션 상태 스냅샷 |
| `SessionDecision` | `domain` | 도메인 정책이 반환하는 판정 값(`Active`, `Revoked`) |
| `SessionLifetimePolicy.evaluate` | `domain` | `SessionFact`와 주입받은 시각(`now`)만으로 만료 여부를 계산하는 순수 함수 |
| `SessionRefreshTransaction.refresh` | `application` | 판정 값에 따라 DB 폐기를 커밋하거나 토큰을 교체하는 트랜잭션 경계 |

```kotlin
// domain: 프레임워크와 I/O가 없는 순수 정책
data class SessionFact(
    val sessionId: UUID,
    val absoluteExpiresAt: Instant,
    val idleExpiresAt: Instant,
    val revokedAt: Instant?,
)

enum class RevocationReason { ALREADY_REVOKED, IDLE_EXPIRED, ABSOLUTE_EXPIRED }

sealed interface SessionDecision {
    data object Active : SessionDecision
    data class Revoked(val reason: RevocationReason) : SessionDecision
}

object SessionLifetimePolicy {
    fun evaluate(session: SessionFact, now: Instant): SessionDecision = when {
        session.revokedAt != null -> SessionDecision.Revoked(RevocationReason.ALREADY_REVOKED)
        !now.isBefore(session.absoluteExpiresAt) -> SessionDecision.Revoked(RevocationReason.ABSOLUTE_EXPIRED)
        !now.isBefore(session.idleExpiresAt) -> SessionDecision.Revoked(RevocationReason.IDLE_EXPIRED)
        else -> SessionDecision.Active
    }
}

// application: 판정 결과를 받아 커밋 여부를 결정하는 트랜잭션 실행 경계
class SessionRefreshTransaction(
    private val sessionStore: SessionStore,
    private val clock: Clock,
) {
    @Transactional
    fun refresh(sessionId: UUID): RefreshOutcome {
        val now = clock.instant()
        val locked = sessionStore.lockById(sessionId)
            ?: return RefreshOutcome.NotFound

        return when (val decision = SessionLifetimePolicy.evaluate(locked, now)) {
            is SessionDecision.Revoked -> {
                sessionStore.markRevoked(locked.sessionId, decision.reason, now)
                // 예외를 던지지 않고 값으로 반환해 폐기 기록을 먼저 커밋한다.
                RefreshOutcome.Rejected(decision.reason)
            }
            SessionDecision.Active -> {
                val rotated = sessionStore.rotateToken(locked.sessionId, now)
                RefreshOutcome.Rotated(rotated)
            }
        }
    }
}
```

- **도메인 정책은 시스템 시계를 읽거나 DB를 조회하거나 수정하지 않음**<br>표시용 만료 시각 계산과 로그인 검증이 같은 순수 함수를 호출해 서로 다른 기준이 적용되지 않게 합니다.
- **정책 판정과 DB 커밋을 분리함**<br>만료 판정에 따른 DB 폐기 기록, 푸시 토큰 정리, 커밋 후 HTTP 오류 반환은 `application` 실행 경계가 수행합니다.
- **외부 입력과 DB 경계에서 타입을 검증한 뒤 내부로 전달함**<br>JDBC 경계에서는 typed getter로 필수 UUID, `Instant`, `Long` 값을 읽고, 필수 값이 null이면 무결성 오류를 반환하며 선택 값만 nullable로 둡니다.
- **요청 처리와 blocking JDBC 트랜잭션의 실행 범위를 명확히 유지함**<br>쓰기 작업을 재수집 가능한 스트림(Flow)의 부수효과로 옮기지 않으며, 호출부가 하나뿐인 작업을 위해 범용 실행기나 공통 상태기계를 먼저 만들지 않습니다.

### 실행 경계의 수명과 자원 정리

**백그라운드 작업과 동시성 자원 해제는 수동 분기 대신 컨테이너 수명과 스코프 가드로 표현합니다(`P-02`).** 컨테이너 수명과 인메모리 `Semaphore`는 단일 인스턴스 내부의 스레드, 연결, 동시 처리량 상한 보호에만 쓰고, 클러스터 간 상호 배제와 주기 작업 조율은 6절과 7절의 DB 상태와 분산 선점을 따릅니다.

- **생성자(`init`)에서 백그라운드 타이머나 스레드를 즉시 기동하지 않음**<br>소유 스코프 없이 생성자에서 스케줄러를 시작하면 테스트 컨텍스트와 종료 시점에 스레드가 누수되므로, Ktor `ApplicationStopping`이나 Spring `SmartLifecycle`(컨테이너 시작과 종료 단계에 맞춰 자원을 열고 닫는 관리형 수명 인터페이스) 같은 컨테이너 수명이나 관리형 실행기 스코프에 결합합니다.
- **세마포어와 인메모리 락은 수동 `if` 해제 분기 대신 스코프 가드로 정리함**<br>여러 `Semaphore`나 인메모리 락을 개별 `if` 분기로 획득하고 해제하면 중간 실패 경로에서 해제가 누락되기 쉬우므로, 획득과 해제를 `try/finally`로 감싼 헬퍼 함수나 `AutoCloseable` 가드 연산자로 묶어 모든 종료 경로에서 정리를 보장합니다.

```kotlin
// 여러 동시성 슬롯을 획득한 역순으로 해제하는 스코프 가드
inline fun <T> withPermits(
    vararg semaphores: Semaphore,
    onRejected: () -> Nothing,
    block: () -> T,
): T {
    val acquired = ArrayList<Semaphore>(semaphores.size)
    try {
        for (semaphore in semaphores) {
            if (!semaphore.tryAcquire()) onRejected()
            acquired.add(semaphore)
        }
        return block()
    } finally {
        for (index in acquired.lastIndex downTo 0) {
            acquired[index].release()
        }
    }
}
```

## 4. 기능 의존과 데이터 소유

**기능 간 의존은 2절 그림과 같은 비순환 단방향 그래프를 유지하고, 허용하는 간선을 ArchUnit 테스트로 고정합니다.**

- **기반 도메인(`identity`)은 다른 기능 패키지를 import하지 않음**<br>계정, 세션, 계정 상태 수명주기처럼 여러 기능이 참조하는 기반 도메인은 외부 기능 의존 없이 유지합니다.
- **모든 기능을 참조하는 중앙 `access-policy` 모듈을 두지 않음**<br>권한 판정은 리소스를 소유한 기능의 순수 정책과 읽기 SQL이 계정, 관계, 차단 사실을 입력받아 계산합니다.
- **기능 사이 쓰기는 소유 기능의 `api`로만 호출함**<br>다른 기능이 소유한 테이블에 직접 쓰거나 내부 repository와 원문 자격에 접근하지 않습니다.
- **교차 `read join`은 읽기 전용 projection의 명시적 예외로만 허용함**<br>교차 `read join`(읽기 전용 목록이나 상세 화면을 만들 때 다른 기능이 소유한 테이블을 한 SQL에서 함께 조회하는 방식)은 현재 권한과 본문을 같은 DB snapshot에서 평가해야 하는 읽기 adapter에만 허용하며, 소유 담당과 함께 SQL과 migration을 검토하고 실제 DB 테스트로 검증합니다.

## 5. 트랜잭션과 동시성

**변경 command는 application use case가 여는 단일 `outer transaction`(최상위 쓰기 트랜잭션) 안에서 실행하고, 쓰기 성격에 따라 자연 멱등 덮어쓰기(같은 요청을 다시 보내도 최종 상태가 같은 쓰기)와 단일 요청 `Idempotency-Key` 영수증 경로를 구분합니다(`P-01`, `P-03`, `P-04`).**

![명령 트랜잭션과 멱등성 파이프라인](images/backend-command-transaction.png)

### 쓰기 유형별 멱등성 기준

| 쓰기 유형 | 예시 | `Idempotency-Key` | 중복과 경합 방지 수단 |
| --- | --- | --- | --- |
| 상태 덮어쓰기(자연 멱등) | 설정 변경, 프로필 갱신, 단건 속성 수정 | 쓰지 않음 | 단일 요청 직접 호출과 `revision` 조건부 갱신 |
| 생성형과 부수효과 쓰기 | 리소스 생성, 메시지 발송, 결제, 외부 웹훅 발행 | 필수(클라이언트 UUID v4) | 단일 요청 `idempotency receipt`와 요청 해시 대조 |

- **자연 멱등 덮어쓰기는 영수증 행을 만들지 않고 단일 요청으로 직접 처리함**<br>같은 요청을 다시 보내도 최종 상태가 같은 쓰기에 매번 영수증 행을 남기면 저장 비용과 분기만 늘어나므로, `Idempotency-Key` 없이 목표 상태와 조건부 버전(`expectedRevision` 필드 또는 `If-Match` 헤더)으로 갱신합니다.
- **생성형과 부수효과 쓰기는 클라이언트 UUID v4 `Idempotency-Key` 헤더로 단일 요청 처리함**<br>`/operations` 같은 사전 준비 경로를 두거나 미확정 상태의 수동 재조회 화면으로 넘기는 사전 준비 후 실행 프로토콜을 기본으로 도입하지 않습니다. 미인증 가입처럼 키를 귀속할 인증 주체가 아직 없는 경계에만 예외적으로 분리합니다.
- **자격과 입력 형식 실패(4xx)는 영수증을 남기지 않고 원래 4xx 오류 응답으로 즉시 거절함**<br>요청 스키마 오류, 필수 값 누락, 권한 부족처럼 쓰기를 실행하기 전 거절되는 4xx 실패는 영수증 테이블에 기록하지 않으며, 4xx 결과를 `200 OK` 성공 본문으로 감싸지 않고 해당 4xx 오류로 바로 반환합니다.
- **이미 완료된 키의 재전송은 요청 해시 일치 시 원래 상태 코드와 응답을 재생하고 불일치 시 `409`로 거절함**<br>같은 `Idempotency-Key`로 요청 경로, 대상, 본문, 조건부 버전(`expectedRevision` 또는 `If-Match`)을 바꿔 보내면 `409 Conflict`로 거절합니다. 요청 해시가 일치하면 최초 처리 시 단일 매퍼로 확정한 상태 코드와 응답 스냅샷을 그대로 재생합니다.

### 단일 `outer transaction` 실행 순서

변경 요청은 인증 주체를 확인한 뒤 한 트랜잭션 안에서 아래 네 단계로 실행합니다. 상태 덮어쓰기는 2단계와 4단계를 건너뛰고 1단계, 3단계, 도메인 변경만 수행합니다.

1. **`lifecycle guard`와 현재 접근 권한 확인**<br>대상 계정 ID를 중복 제거 후 정렬해 행 잠금을 획득하고 모든 계정이 여전히 `ACTIVE` 상태인지 검사합니다. 공유 대상이나 타인 리소스 쓰기는 현재 접근 권한도 함께 확인해 권한이 회수된 뒤에는 신규 실행과 `receipt replay`를 모두 차단합니다.
2. **`idempotency receipt` 조회(생성형과 부수효과 쓰기)**<br>`(actor_id, idempotency_key)` `UNIQUE` 제약으로 보호된 영수증을 조회해 요청 해시가 다르면 `409 Conflict`를 반환하고, 일치하면 쓰기를 건너뛰고 저장된 완료 결과 스냅샷을 재생(`receipt replay`)합니다.
3. **신규 요청의 도메인 불변 조건과 `revision` 검사**<br>신규 요청의 소유권, 도메인 불변 조건, 낙관적 동시성 버전 번호(`revision`)를 검사하며, 입력 형식이나 조건이 맞지 않으면 영수증을 기록하지 않고 즉시 거절합니다.
4. **도메인 변경과 영수증 원자적 커밋**<br>소유 기능의 데이터 변경과 `idempotency receipt`(키가 필요한 쓰기에 한함) 저장을 같은 PostgreSQL 트랜잭션에서 커밋합니다. 외부 결제나 알림 호출이 필요한 부수효과는 이 트랜잭션 안에서 도메인 상태, 영수증, 작업 또는 outbox 기록까지만 커밋하고 실제 외부 I/O는 7절의 비동기 worker가 잠금 밖에서 수행합니다.

| 컴포넌트 | 계층 | 수행하는 작업 |
| --- | --- | --- |
| `AccountLifecycleGuard.lockActiveAccounts` | `identity.api` 구현 | 정렬된 계정 ID 잠금 및 `ACTIVE` 재검사(`Propagation.MANDATORY`) |
| `IdempotencyReceiptStore` | `infrastructure` | `UNIQUE` 키 기반 요청 해시 대조, 완료 스냅샷 조회 및 저장 |
| `CreateItemUseCase.execute` | `content.application` | 단일 `outer transaction` 시작, 현재 권한 확인, 멱등 생성과 커밋 |

```kotlin
// identity.api 구현체: 호출자의 트랜잭션 안에서만 동작하는 lifecycle guard
class AccountLifecycleGuard(
    private val accountLockPort: AccountLockPort,
) {
    @Transactional(propagation = Propagation.MANDATORY)
    fun lockActiveAccounts(accountIds: Collection<UUID>) {
        val orderedIds = accountIds.distinct().sorted()
        val accounts = accountLockPort.lockAllByIds(orderedIds)
        check(accounts.size == orderedIds.size && accounts.all { it.status == AccountStatus.ACTIVE }) {
            "One or more target accounts are not ACTIVE."
        }
    }
}

// content.application: 생성형 쓰기의 단일 outer transaction과 단일 요청 멱등성
class CreateItemUseCase(
    private val lifecycleGuard: AccountLifecycleGuard,
    private val accessPolicy: ItemAccessPolicy,
    private val receiptStore: IdempotencyReceiptStore,
    private val itemStore: ItemStore,
) {
    @Transactional
    fun execute(command: CreateItemCommand): CreateItemOutcome {
        // 1. 정렬된 행 잠금, ACTIVE 재검사, 현재 접근 권한 확인(신규와 재생에 공통 적용)
        lifecycleGuard.lockActiveAccounts(listOf(command.actorId, command.targetOwnerId))
        if (!accessPolicy.canCreateIn(command.actorId, command.targetOwnerId)) {
            return CreateItemOutcome.AccessDenied
        }

        // 2. 이미 완료된 키면 해시 일치 시 동일 결과 스냅샷 재생, 불일치 시 409 거절
        receiptStore.find(command.actorId, command.idempotencyKey)?.let { existing ->
            if (existing.requestHash != command.requestHash) {
                return CreateItemOutcome.IdempotencyConflict
            }
            return CreateItemOutcome.Applied(existing.snapshot, replayed = true)
        }

        // 3. 신규 요청의 도메인 정책 검사(4xx 실패는 영수증을 남기지 않고 즉시 반환)
        val validated = ItemCreatePolicy.validate(command)
            ?: return CreateItemOutcome.InvalidInput

        // 4. 데이터 변경과 idempotency receipt를 같은 DB 트랜잭션에서 원자적으로 커밋
        val created = itemStore.insert(validated)
        val snapshot = ItemReceiptSnapshot(created.id, created.revision)
        receiptStore.save(
            actorId = command.actorId,
            key = command.idempotencyKey,
            requestHash = command.requestHash,
            snapshot = snapshot,
        )
        // web 계층의 단일 매퍼가 신규와 재생 모두 같은 HTTP 상태 코드(201)와 DTO로 직렬화한다.
        return CreateItemOutcome.Applied(snapshot, replayed = false)
    }
}
```

- **`lifecycle guard`는 `Propagation.MANDATORY`로만 실행함**<br>호출자가 트랜잭션을 열지 않으면 즉시 실패하게 두고, 이 경계에서 `REQUIRES_NEW`를 쓰지 않습니다([Spring 트랜잭션 전파](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html)).
- **행 잠금 안에 외부 I/O와 대량 정리를 넣지 않음**<br>여러 행을 정렬된 식별자 순서로 잠가 교착 상태를 막되, 외부 HTTP 호출, 파일 I/O, 대량 정리, 사용자 대기는 잠금 밖으로 분리합니다.
- **폐기 기록이 필요한 인증 실패는 커밋 후 HTTP 오류로 변환함**<br>3절 `SessionRefreshTransaction` 예시처럼 잠금, 재사용 확인, 자격 검증, 상태 확인, 토큰 교체 순서를 지키고, 폐기 결과를 값으로 반환해 트랜잭션을 커밋한 뒤 HTTP 오류 응답으로 매핑합니다.
- **신규 응답과 `receipt replay`는 같은 단일 매퍼와 primary DB 현재 권한을 적용함**<br>권한 확인과 본문 조회를 서로 다른 DB snapshot으로 나누지 않으며, `receipt replay`도 현재 인증과 접근 권한이 유지되는 범위에서만 최초 처리와 동일한 상태 코드와 응답 DTO를 반환합니다.

## 6. 확장 순서와 변경 조건

**모듈 분리나 서비스 분리보다 SQL, 인덱스, 잠금 시간, 연결 예산을 먼저 실측하고, 세션과 영수증과 job 상태는 DB에 저장해 인스턴스 간 상태를 공유하지 않습니다.**

| 관측한 문제 | 먼저 확인할 대상 | 다음 단계 선택 조건 |
| --- | --- | --- |
| 조회 지연, 높은 DB 부하 | 실행계획, 인덱스, N+1, projection, 페이지 크기 | 최적화 후에도 읽기가 오래 걸리면 캐시, 검색, 복제본 평가 |
| CPU, HTTP 동시 처리 포화 | SQL, 잠금 시간, 연결 여유, timeout | DB 여유가 있으면 stateless 인스턴스 추가 |
| 같은 계정 행 잠금 대기 | 트랜잭션 시간, 외부 I/O, 집중 계정, 명령 빈도 | 불변 조건을 유지하는 좁은 직렬화나 버전 계약 검토 |
| DB connection 부족 | 인스턴스별 pool, worker, migration, 관리 연결 합계 | DB 연결 예산 안에서 pool, 동시성, 대기열 조정 |
| 의존성, 소유 팀, 빌드 시간 문제 | 기존 기능 경계와 순환 여부 | 컴파일 격리나 소유 이점이 확인되면 Gradle 모듈 추출 |
| 독립 배포, 가용성, 부하 요구 | 오래 걸리는 단계와 도메인 소유 | 분산 정합성 계약과 운영 담당을 갖춘 뒤 서비스 분리 |

- **임의의 사용자 수나 TPS를 분리 기준으로 삼지 않음**<br>목표 지연, 오류율, 가용성과 부하 시나리오를 실측한 결과로 확장 단계를 결정합니다.
- **로컬 메모리 상태를 정합성의 근거로 쓰지 않음**<br>로컬 map, 프로세스 메모리 잠금, 단일 프로세스 scheduler 대신 DB 상태를 기준으로 동작합니다.
- **DB 비동기 복제본은 권한 판정 조회에 쓰지 않음**<br>복제본은 최신 커밋보다 늦을 수 있으므로([PostgreSQL 복제](https://www.postgresql.org/docs/current/warm-standby.html)), 캐시나 검색엔진을 추가할 때도 권한 회수 뒤 과거 본문이나 개수를 반환하지 않는지 검증합니다.

## 7. 비동기 작업, 무중단 DB 변경, schema 호환성

**오래 걸리는 후속 작업은 수락 트랜잭션에서 상태 전환과 job 기록까지만 커밋하고 비동기 worker가 처리하며, 스키마 변경은 `Expand-Contract`(새 스키마를 먼저 추가해 구버전과 공존시킨 뒤 전환이 끝나면 옛 스키마를 제거하는 방식) 6단계로 진행합니다.**

![무중단 스키마 변경 6단계와 작업자 선점 구조](images/backend-zero-downtime-migration.png)

### 비동기 작업자 선점

- **단일 프로세스 무잠금 배치와 폴링을 두지 않음**<br>여러 인스턴스가 동시에 `@Scheduled` 대량 정리나 폴링을 실행하면 중복 처리와 긴 테이블 잠금이 발생하므로(`P-02`), 주기 정리 작업은 분산 잠금이나 배치 단위 선점으로 제어합니다. 한 트랜잭션에 여러 테이블의 대량 삭제를 묶지도 않습니다.
- **다중 worker는 짧은 claim 트랜잭션으로 작업을 선점함**<br>`FOR UPDATE SKIP LOCKED`(다른 worker가 잠근 행을 건너뛰어 다음 대기 job을 선택하는 PostgreSQL 잠금 절)로 job을 선점하고, 고유 `lease token`(선점 시점의 실행 식별자)을 기록한 뒤 잠금을 해제하고 실제 작업을 수행합니다.
- **완료와 재시도 갱신은 `lease token` 일치 조건으로 제한함**<br>DB의 `lease token`이 자기 토큰과 같을 때만 상태를 갱신해 지연된 이전 worker가 새 선점 결과를 덮어쓰지 못하게 하며, 작업 자체도 재실행해도 결과가 같게 구현합니다.
- **`SKIP LOCKED`는 job claim에만 쓰고 외부 발송에는 outbox를 둠**<br>일반 권한 조회의 일관성 처리에 `SKIP LOCKED`를 쓰지 않으며, 외부 알림이나 웹훅 발송은 outbox(전송할 이벤트를 같은 DB 트랜잭션 테이블에 먼저 저장하는 방식)와 수신 측 중복 처리를 함께 설계합니다.

### 무중단 스키마 변경과 호환성

| 단계 | 수행 작업 |
| --- | --- |
| 1. expand | migrator CLI로 nullable 컬럼이나 새 테이블 추가(기존 경로 유지) |
| 2. 호환 앱 배포 | 구 스키마와 새 스키마를 모두 읽고 쓰는 앱 배포 |
| 3. 작은 backfill | 과거 데이터를 작은 batch 단위로 채워 긴 테이블 잠금과 테이블 크기 증가(bloat) 방지 |
| 4. constraint 검증 | `NOT VALID` 제약을 붙인 뒤 쓰기를 막지 않는 방식으로 검증 |
| 5. 구버전 제거 | 새 컬럼과 계약만 읽고 쓰는 앱 배포 후 구버전 인스턴스 종료 |
| 6. contract | 구버전 runtime 종료 확인 뒤 옛 컬럼과 테이블 삭제 |

- **runtime DML 계정과 migrator DDL 계정을 분리함**<br>migration CLI는 `migrate`와 `validate`만 실행하고 종료하며, HTTP runtime은 startup Flyway를 끄고 DDL 권한을 받지 않습니다.
- **migration 전 잠금과 실행계획을 확인하고 앱 rollback과 DB down migration을 구분함**<br>실제 운영 검증 전에는 무중단이나 복구 시간을 단정하지 않습니다.
- **`schema_compatibility` 테이블로 runtime 계약 버전을 검사함**<br>runtime은 `SELECT` 권한만으로 `schema_compatibility`(허용하는 runtime 계약 버전 범위를 저장한 DB 테이블)를 조회해, 자기 버전이 범위 밖이거나 조회에 실패하면 readiness가 HTTP 503을 반환하게 합니다.
- **readiness와 liveness의 검사 대상을 분리함**<br>readiness는 실제 DB 연결과 스키마 호환성을 포함하고 liveness는 외부 DB를 포함하지 않으며, background worker의 지연과 실패는 별도 지표, 경보, worker health로 구분합니다.

## 8. 기능 PR에서 확인할 것

**기능 PR을 병합하기 전에 패키지 경계, 실제 PostgreSQL 동작, CI 실행 결과를 모두 확인합니다.**

- **다른 기능은 허용된 `api`만 import하고 기능 의존에 순환이 없음**
- **`domain`과 `api`가 프레임워크를 참조하지 않고 `web`이 `infrastructure`를 직접 참조하지 않음**
- **금지 의존을 넣은 테스트 fixture로 ArchUnit 경계 검사가 실제로 실패하는지 확인함**
- **DB를 사용하는 기능은 migration, 현재 권한 projection, 조건부 갱신, 생성형 쓰기의 멱등 재생과 `409` 충돌, 잠금 경합을 실제 PostgreSQL에서 검증함**
- **포맷, 정적 검사, 테스트, 실행 JAR 생성 중 하나라도 CI에서 실패하면 병합 전에 수정함**
