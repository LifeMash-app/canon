# 백엔드 아키텍처와 실행 경계

**제품 서버는 단일 실행 서버와 단일 Gradle 프로젝트의 모듈러 모놀리스로 시작하고, 기능 경계는 패키지와 ArchUnit 검사로 나눕니다.** 도메인은 현재 사실과 시각을 입력받아 결정을 반환하고, HTTP 처리, SQL, 외부 호출, 자원 정리는 실행 경계가 소유합니다. 이 문서는 [공통 설계 원칙](../../principles/README.md)의 `P-01`, `P-02`, `P-03`, `P-04`, `P-05`를 Spring Boot와 PostgreSQL 서버에 적용하는 기준입니다.

## 1. 구조 선택

| 선택지 | 판단 |
| --- | --- |
| 단일 Gradle 프로젝트와 기능별 패키지 | 기본 구조 |
| app, domain, postgres 3개 기술 모듈 | 쓰지 않음 |
| 기능별 Gradle 모듈 | 조건을 채우면 다음 단계 |
| 마이크로서비스 | 첫 구조에 넣지 않음 |

- **단일 Gradle 프로젝트와 기능별 패키지로 시작함**<br>아직 고정하지 않은 도메인을 빈 빌드 모듈로 먼저 나누지 않고, 실제 기능 코드와 함께 경계를 검증합니다.
- **기술층 모듈로 나누지 않음**<br>기능 소유보다 기술층을 먼저 나누면 모든 기능의 코드가 섞인 큰 domain 모듈과 DB 모듈이 생기기 쉽습니다.
- **기능별 Gradle 모듈은 이점을 확인한 뒤 추출함**<br>컴파일 격리, 서로 다른 의존성, 빌드나 소유 팀 분리의 이점이 실제로 생기면 기존 기능 경계대로 추출합니다.
- **마이크로서비스는 분산 정합성 계약 없이 만들지 않음**<br>권한 회수, 탈퇴, 저장을 단일 DB 트랜잭션에서 보장하는 이점이 크므로, 운영 비용과 분산 정합성 문제를 먼저 끌어들이지 않습니다.

Spring Modulith도 기능 패키지의 API와 내부 구현을 구별하는 모델을 설명하지만([공식 모듈 모델](https://docs.spring.io/spring-modulith/reference/fundamentals.html)), 필요한 의존 규칙은 [ArchUnit](https://www.archunit.org/userguide/html/000_Index.html)으로 먼저 검사하고 별도 runtime 의존성을 성급히 추가하지 않습니다.

## 2. 물리 구조와 기능 패키지

HTTP runtime과 DB migration CLI는 실행 파일과 DB 자격을 분리합니다. 아래 그림은 단일 Gradle 프로젝트 안에서 기능 내부를 5개 패키지로 나누는 경계와, 기능 사이 의존을 순환 없는 그래프로 제한하는 방식을 함께 보여 줍니다.

![모듈러 모놀리스 5계층 패키지와 비순환 기능 의존 그래프](images/backend-modular-monolith.png)

```text
src/main/kotlin/com/example/backend/
  Application.kt
  platform/
    security/        # HTTP 보안 설정
    persistence/     # 기술 schema readiness 검사
  features/
    <feature>/
      api/           # 다른 기능이 호출하는 공개 인터페이스와 불변 계약
      application/   # use case, 기능 사이 facade 구현, command 트랜잭션, port
      domain/        # 값, 상태, 순수 정책, 불변 조건
      infrastructure/# SQL, 영속 매핑, 외부 연동 adapter
      web/           # HTTP controller, 요청과 응답 DTO, 입력 형식 변환
```

각 `features.<기능>`은 실제로 필요한 하위 패키지만 만들고, 다섯 개를 미리 비워 두지 않습니다.

| 패키지 | 역할 | 참조할 수 있는 것 |
| --- | --- | --- |
| `api` | 다른 기능이 호출하는 인터페이스와 불변 계약 | 자기 기능의 계약 |
| `application` | use case, command 트랜잭션, port | 자기 `api`, `domain`, port와 허용한 다른 기능의 `api` |
| `domain` | 값, 상태, 순수 정책, 불변 조건 | 언어 표준 라이브러리와 JDK |
| `infrastructure` | SQL, 영속 매핑, 외부 연동 adapter | 자기 port와 `domain`, 허용한 다른 기능의 `api` |
| `web` | HTTP controller, 요청과 응답, 입력 형식 변환 | 자기 `application`과 `api` |

- **`api`는 프레임워크와 내부 구현을 참조하지 않음**<br>Spring, SQL, `platform`, `application`, `infrastructure`, `web`을 참조하지 않습니다.
- **`domain`은 Spring, HTTP, SQL, 파일, 네트워크, 비동기 실행기에 의존하지 않음**<br>ArchUnit으로 이 경계를 검사합니다.
- **`web`은 repository와 다른 기능 내부에 직접 접근하지 않음**
- **HTTP DTO와 기능 사이 API 계약, 저장 레코드와 도메인 모델을 구별함**<br>불필요한 변환이나 인터페이스를 모든 클래스에 강제하지 않지만, ORM entity나 내부 영속 레코드를 외부 API로 반환하지 않습니다.
- **같은 Gradle 모듈 안의 기능 격리는 패키지 검사와 리뷰로 함**<br>Kotlin `internal`은 같은 Gradle 모듈 안의 기능을 서로 격리하지 않습니다.
- **`platform`에는 도메인을 모르는 기반만 둠**<br>`CommonService`, 공통 repository, 모든 entity의 상속 기반, 기능 DTO를 모으는 패키지를 만들지 않고, 같은 의미가 실제로 반복되는지 확인한 뒤 공통화합니다.

## 3. 순수 도메인 규칙과 명시적 실행 경계

**분기할 수 있는 상태와 규칙은 순수 함수로 표현하고, 트랜잭션 안에서 반드시 지켜야 하는 작업 순서는 명시적으로 실행합니다.**

![백엔드 순수 도메인 정책과 명시적 실행 경계](../../images/backend-state-and-effects.png)

아래 예시는 세션 만료 판정(순수 도메인)과 DB 폐기 기록 커밋(트랜잭션 실행 경계)을 분리한 구조입니다.

- `SessionFact`: DB에서 행 잠금으로 읽어 온 세션 상태 스냅샷입니다.
- `SessionDecision`: 도메인 정책이 반환하는 판정 결과(`Active` 또는 `Revoked`)입니다.
- `SessionLifetimePolicy.evaluate`: 현재 시각(`now`)을 외부에서 주입받아 만료 여부와 사유만 계산하며, 시스템 시계를 읽거나 DB를 건드리지 않습니다.
- `SessionRefreshTransaction`: 판정이 `Revoked`이면 예외를 바로 던져 롤백하지 않고, 폐기 기록을 DB에 저장한 뒤 결과를 값으로 반환해 트랜잭션을 정상 커밋합니다. 호출한 상위 경계가 그 값을 보고 HTTP 오류로 바꿉니다.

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

// application: 판정 결과를 받아 커밋 여부를 소유하는 트랜잭션 실행 경계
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

- **도메인 정책은 시스템 시계를 읽거나 DB를 수정하지 않음**<br>표시용 만료 시각과 로그인 검증도 같은 순수 계산을 써서 기준이 어긋나지 않게 합니다.
- **순수 정책의 판정과 실제 변경 커밋을 같은 뜻으로 다루지 않음**<br>만료 판정에 따른 DB 폐기 기록, 푸시 토큰 정리, 커밋 후 HTTP 오류 반환 같은 부수효과는 트랜잭션 실행 경계가 소유합니다.
- **외부 입력과 DB 경계에서 타입을 검증한 뒤 내부로 넘김**<br>JDBC 경계에서는 typed getter로 필수 UUID, `Instant`, `Long` 값을 확인하고, 필수 값이 비면 무결성 오류로 처리하며 선택값만 nullable로 유지합니다.
- **선언형은 모든 서버 코드를 Flow나 WebFlux로 바꾼다는 뜻이 아님**<br>Spring MVC와 blocking JDBC 기반 서버에서는 HTTP 요청과 트랜잭션 범위를 유지하며, 쓰기 작업을 재수집 가능한 스트림의 부수효과로 만들지 않습니다. 쓰는 곳이 하나뿐인 작업을 위해 범용 실행기, 공통 상태기계, 새 Gradle 모듈을 먼저 만들지 않습니다.

## 4. 기능 의존과 데이터 소유

기능 간 협력은 2절 그림처럼 순환 없는 단방향 그래프를 유지하고, 허용 간선을 ArchUnit 테스트로 고정합니다. 예시에서 계정(`identity`), 핵심 리소스(`content`), 관계(`people`), 안전(`safety`), 정리 조정(`maintenance`) 다섯 기능은 아래 규칙으로 협력합니다.

- **기반 도메인(`identity`)은 다른 기능을 호출하지 않음**<br>계정, 세션, 계정 상태 수명주기처럼 모든 기능이 의존하는 기반은 의존 차수를 0으로 유지합니다.
- **모든 기능을 호출하는 중앙 `access-policy` 모듈을 두지 않음**<br>권한 판정은 해당 리소스를 소유한 기능의 순수 정책과 읽기 SQL이 계정, 관계, 차단 사실을 입력받아 계산해 순환 의존을 막습니다.
- **기능 사이 쓰기는 소유 기능의 `api`로만 함**<br>다른 기능의 테이블에 직접 쓰거나 내부 repository와 원문 자격에 접근하지 않습니다.
- **읽기 전용 projection의 교차 `read join`은 명시적 예외로 검토함**<br>교차 `read join`은 읽기 전용 화면이나 목록을 만들 때 다른 기능이 소유한 테이블을 한 SQL에서 함께 조회하는 예외 방식입니다. 현재 권한과 본문을 같은 DB snapshot에서 평가해야 하는 읽기 adapter에 한해 소유 담당과 함께 SQL과 migration을 검토하고 실제 DB 테스트로 검증합니다.

## 5. 트랜잭션과 동시성

변경 command의 트랜잭션은 application use case가 시작하고 커밋하며, 기능 API 호출마다 독립 트랜잭션을 만들지 않습니다.

![명령 트랜잭션과 멱등성 파이프라인](images/backend-command-transaction.png)

파이프라인에서 반복해 쓰는 용어는 아래와 같습니다.

| 용어 | 뜻 |
| --- | --- |
| `outer transaction` | application use case가 열고 닫는 단일 쓰기 트랜잭션 경계 |
| `lifecycle guard` | 대상 계정의 행을 정렬 순서로 잠그고 여전히 `ACTIVE` 상태인지 재검사하는 진입 검사 |
| `idempotency receipt` | 클라이언트가 보낸 `Idempotency-Key`와 처리 결과 메타데이터를 DB에 함께 기록한 영수증 레코드 |
| `receipt replay` | 이미 처리된 키로 재시도 요청이 왔을 때 쓰기를 반복하지 않고 저장된 결과 메타데이터를 되돌려 주는 동작 |
| `revision` | 낙관적 동시성 검사를 위해 리소스가 바뀔 때마다 증가시키는 버전 번호 |

아래 예시는 네 단계가 한 outer transaction 안에서 실행되는 형태를 보여 줍니다.

- `AccountLifecycleGuard.lockActiveAccounts`: 대상 계정 ID를 중복 제거 후 정렬해 `SELECT ... FOR UPDATE`로 잠그고, 탈퇴나 정지 상태가 아닌지 확인합니다. `Propagation.MANDATORY`를 걸어 호출자가 트랜잭션을 열지 않으면 즉시 실패합니다.
- `IdempotencyReceiptStore`: 같은 `Idempotency-Key`로 이미 커밋된 결과가 있으면 쓰기를 건너뛰고 저장된 메타데이터를 반환합니다.
- `SaveItemUseCase.execute`: 신규 요청일 때만 현재 권한과 `expectedRevision`을 검사한 뒤 리소스 변경과 receipt 저장을 같은 PostgreSQL 커밋에 묶습니다.

```kotlin
// identity.api 구현체: 호출자의 트랜잭션 안에서만 동작하는 lifecycle guard
class AccountLifecycleGuard(
    private val accountLockPort: AccountLockPort,
) {
    @Transactional(propagation = Propagation.MANDATORY)
    fun lockActiveAccounts(accountIds: Collection<UUID>) {
        // 교착 상태를 막기 위해 항상 정렬하고 중복을 제거한 순서로 잠근다.
        val orderedIds = accountIds.distinct().sorted()
        val accounts = accountLockPort.lockAllByIds(orderedIds)
        check(accounts.size == orderedIds.size && accounts.all { it.status == AccountStatus.ACTIVE }) {
            "One or more target accounts are not ACTIVE."
        }
    }
}

// content.application: 단일 outer transaction을 소유하는 command use case
class SaveItemUseCase(
    private val lifecycleGuard: AccountLifecycleGuard,
    private val receiptStore: IdempotencyReceiptStore,
    private val itemStore: ItemStore,
) {
    @Transactional
    fun execute(command: SaveItemCommand): SaveItemOutcome {
        // 1. 정렬된 행 잠금 + ACTIVE 재검사
        lifecycleGuard.lockActiveAccounts(listOf(command.actorId, command.targetOwnerId))

        // 2. 이미 적용된 요청 키면 저장된 결과 메타데이터만 재반환 (receipt replay)
        receiptStore.find(command.actorId, command.idempotencyKey)?.let { existing ->
            return SaveItemOutcome.Replayed(existing.itemId, existing.appliedRevision)
        }

        // 3. 신규 요청에만 소유권, 정책, expectedRevision 검사
        val current = itemStore.findById(command.itemId)
        val validated = ItemWritePolicy.validate(current, command)

        // 4. 데이터 변경과 idempotency receipt를 같은 DB 트랜잭션에 커밋
        val saved = itemStore.save(validated)
        receiptStore.save(command.actorId, command.idempotencyKey, saved.id, saved.revision)
        return SaveItemOutcome.Applied(saved.id, saved.revision)
    }
}
```

- **lifecycle guard는 호출한 쪽의 트랜잭션 안에서만 실행함**<br>`MANDATORY` 전파 설정으로 검사하고 이 경계에서 `REQUIRES_NEW`를 쓰지 않습니다([Spring 트랜잭션 전파](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html)).
- **여러 행을 잠글 때는 항상 정렬된 식별자 순서로 잠금**<br>교착 상태를 막고, 같은 계정의 쓰기 직렬화 비용을 감수하되 외부 HTTP, 파일 I/O, 대량 정리, 사용자 대기를 잠금 안에 두지 않습니다.
- **토큰 갱신과 폐기처럼 실패 기록을 남겨야 하는 인증 흐름은 트랜잭션 커밋 뒤 오류로 변환함**<br>3절 예시처럼 잠금, 재사용 확인, 자격 검증, 상태 확인, 토큰 교체 순서를 지키고, 폐기 결과를 값으로 반환해 커밋한 뒤 HTTP 오류로 넘깁니다.
- **새 조회는 primary DB의 현재 조건을 적용함**<br>권한을 확인한 뒤 다른 snapshot에서 본문을 가져오는 방식에 의존하지 않고, `receipt replay`도 현재 인증과 세션을 다시 확인한 뒤 과거 본문 없이 결과 메타데이터만 반환합니다.

## 6. 확장 순서와 변경 조건

서버 인스턴스를 늘린다고 기능 모듈 분리나 마이크로서비스가 필요해지지는 않습니다. 세션, receipt, job 상태는 DB에 두고 로컬 map, 메모리 잠금, 단일 프로세스 scheduler를 정합성의 근거로 삼지 않습니다.

| 관측한 문제 | 먼저 할 일 | 다음 선택 조건 |
| --- | --- | --- |
| 조회 지연, 높은 DB 부하 | 실행계획, 인덱스, N+1, projection, 조회 범위와 page 확인 | 그래도 읽기가 오래 걸리면 캐시, 검색, 복제본 평가 |
| CPU, HTTP 동시 처리 포화 | SQL, lock, connection 여유와 timeout 확인 | DB에 여유가 있으면 stateless 인스턴스 추가 |
| 같은 계정 lock 대기 | 트랜잭션 시간, 외부 I/O, 요청 집중 계정, 명령 빈도 측정 | 불변 조건을 지키는 더 좁은 직렬화나 버전 계약 검토 |
| DB connection 부족 | 인스턴스별 pool과 worker, migration, 관리용 연결 합계 제한 | DB 연결 예산 안에서 pool, 동시성, 대기열 조정 |
| 의존성, 소유 팀, 빌드 시간 문제 | 기존 기능 경계를 Gradle 모듈로 추출 | 컴파일 격리나 소유 이점을 확인하고 순환 없이 나눌 수 있을 때 |
| 독립 배포, 가용성, 부하 요구 | 실제로 오래 걸리는 단계와 도메인 소유 확인 | 분산 환경 계약과 운영 담당을 갖춘 뒤 서비스 분리 |

- **임의의 사용자 수나 TPS를 분리 기준으로 정하지 않음**<br>목표 지연, 오류, 가용성과 부하 시나리오를 실측한 뒤 결정합니다.
- **DB 비동기 복제본은 권한 판정 조회에 쓰지 않음**<br>복제본은 최신 커밋보다 늦을 수 있으므로([PostgreSQL 복제](https://www.postgresql.org/docs/current/warm-standby.html)), 캐시나 검색엔진을 추가해도 권한 회수 뒤 과거 본문이나 개수를 반환하지 않는 검증을 통과해야 합니다.

## 7. 비동기 작업, 무중단 DB 변경, schema 호환성

**탈퇴나 대량 정리처럼 오래 걸리는 후속 작업은 수락 트랜잭션에서 상태 전환과 정리 job 기록까지만 커밋하고, 비동기 worker가 작은 batch로 처리합니다.**

![무중단 스키마 변경 6단계와 작업자 선점 구조](images/backend-zero-downtime-migration.png)

운영과 마이그레이션 경계에서 쓰는 핵심 개념은 아래와 같습니다.

| 용어 | 뜻 |
| --- | --- |
| `lease token` | worker가 작업을 선점할 때 job 행에 기록하는 고유 실행 토큰 |
| `FOR UPDATE SKIP LOCKED` | 다른 worker가 이미 잠근 행을 기다리지 않고 건너뛰어 다음 대기 job을 집는 PostgreSQL 잠금 절 |
| `expand/contract` | 새 스키마를 먼저 추가(expand)해 구버전과 공존시킨 뒤 전환이 끝나면 옛 스키마를 제거(contract)하는 무중단 변경 방식 |
| `schema_compatibility` | 현재 DB 스키마가 허용하는 runtime 계약 버전 범위를 기록해 두는 메타데이터 테이블 |

- **다중 worker는 짧은 claim 트랜잭션과 `lease token`으로 작업을 선점함**<br>잠금을 해제한 뒤 실제 작업을 처리하고, 실패나 충돌로 재실행해도 같은 결과가 되게 만듭니다. 완료나 재시도 상태를 기록할 때는 DB의 `lease token`이 자기 토큰과 일치할 때만 갱신해, 지연된 이전 worker가 새 claim을 덮어쓰지 못하게 막습니다.
- **`SKIP LOCKED`는 job claim에만 씀**<br>일반 권한 조회의 일관성 문제를 해결하는 데 쓰지 않습니다.
- **외부 발송에는 outbox와 수신 측 중복 처리를 함께 설계함**
- **runtime DML 자격과 migrator DDL 자격을 분리함**<br>migration CLI는 `migrate`와 `validate`만 실행하고 종료하며, HTTP runtime은 startup Flyway를 끄고 DDL 자격을 받지 않습니다.

무중단 DB 변경은 위 그림의 6단계 순서로 진행합니다.

1. **expand**: nullable 컬럼이나 새 테이블을 추가하고 기존 경로는 그대로 유지합니다.
2. **호환 앱 배포**: 구 스키마와 새 스키마를 모두 읽고 쓸 수 있는 앱을 배포합니다.
3. **작은 backfill**: 과거 데이터를 작은 batch 단위로 채워 긴 테이블 잠금과 bloat를 피합니다.
4. **constraint 검증**: `NOT VALID` 제약을 붙인 뒤 쓰기를 막지 않는 방식으로 검증합니다.
5. **구버전 제거**: 새 컬럼과 계약만 사용하는 앱을 배포해 구버전 인스턴스를 모두 내립니다.
6. **contract**: 구버전 runtime이 완전히 내려간 뒤 더 이상 쓰지 않는 컬럼이나 테이블을 삭제합니다.

- **migration 전에 lock, 오래된 트랜잭션, 실행계획을 확인함**
- **앱 rollback과 DB down migration을 같은 작업으로 보지 않음**<br>실제 운영 검증 전에는 무중단이나 복구 시간을 보장하지 않습니다.
- **`schema_compatibility` 표로 runtime과 DB 계약을 맞춤**<br>runtime은 `SELECT` 권한만으로 자기 계약 버전이 허용 범위 안에 있는지 검사해, 범위 밖이거나 테이블 접근에 실패하면 readiness를 503으로 내립니다.
- **readiness는 실제 DB 연결을 포함하고 liveness는 외부 DB를 포함하지 않음**<br>background worker의 지연과 실패는 readiness가 아니라 별도 지표, 경보, worker health로 구분합니다.

## 8. 기능 PR에서 확인할 것

- **다른 기능은 허용한 `api`만 import하고 기능 의존에 순환이 없음**
- **`domain`과 `api`가 프레임워크에 의존하지 않고 `web`이 `infrastructure`를 직접 참조하지 않음**
- **금지 의존을 넣은 테스트 fixture로 경계 검사가 실제로 실패를 찾는지 확인함**
- **DB를 붙이면 migration, 현재 권한 projection, 조건부 갱신, receipt, 잠금 경합을 실제 PostgreSQL에서 검증함**
- **포맷, 정적 검사, 테스트, 실행 JAR 생성 중 하나라도 CI에서 실패하면 병합 전에 고침**
