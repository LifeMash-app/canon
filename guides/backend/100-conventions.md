# 백엔드 개발 컨벤션

**백엔드 코드는 기능 패키지 안에서 변경하고, 코드와 테스트, API 계약, migration을 한 변경에서 함께 검토합니다.** 저장소 공통 규칙은 [개발 컨벤션](../../conventions/README.md)을, 패키지 경계와 트랜잭션 구조는 [백엔드 아키텍처와 실행 경계](000-architecture.md)를 따릅니다. 이 문서는 Spring Boot와 PostgreSQL 서버를 구현할 때 적용하는 Kotlin 코드 스타일, HTTP와 오류 계약, SQL 안전성, 보안, 테스트 기준을 정합니다.

## 1. 변경 단위와 Kotlin 구현 규칙

**한 변경은 사용자 흐름 하나나 기반 문제 하나를 끝내는 크기로 유지하고, 불변 DTO와 생성자 주입을 기본으로 씁니다.** 기능별 5개 패키지 배치와 `api` 접근 규칙은 [물리 구조와 기능 패키지](000-architecture.md#2-물리-구조와-기능-패키지)를 따릅니다.

- **검증되지 않은 기존 코드를 구현 템플릿으로 복사하지 않음**<br>새 기능은 이 문서와 아키텍처 기준에 맞춰 작성합니다.
- **인터페이스는 교체할 구현이나 경계가 있을 때만 선언함**<br>외부 I/O 경계, 테스트나 운영에서 구현을 교체하는 포트, 기능 사이 `api` 계약에만 인터페이스를 두고, 구현체가 하나뿐인 Service에 `ServiceImpl`을 습관적으로 만들지 않습니다.
- **DTO는 불변 `data class`로 만들고 영속 모델은 API 응답으로 반환하지 않음**<br>HTTP DTO와 DB 영속 모델을 분리해 내부 컬럼 변경이 API 계약에 바로 노출되지 않게 합니다.
- **의존성은 생성자로 주입함**<br>필드 주입이나 전역 service locator를 쓰지 않습니다.
- **nullable은 값이 실제로 없을 수 있을 때만 쓰고 불변 조건은 값 객체로 고정함**<br>입력 누락이나 파싱 오류를 `!!`나 넓은 `catch`로 무시하지 않고 경계에서 검증합니다.
- **이름과 포맷은 공통 컨벤션과 Kotlin 정적 분석 기준을 따름**<br>이름 표기와 금지 이름은 [N-01, N-07](../../conventions/rules/naming.md), 공통 포맷 규칙은 [S-01, S-02, S-07](../../conventions/rules/static-analysis.md), Kotlin detekt 기준값과 반환 타입 규칙은 [Kotlin 정적 분석 기준](../kotlin/100-static-analysis.md)을 따릅니다.

## 2. HTTP와 오류

**공개 API는 버전 경로(`/v1`) 아래에서 OpenAPI 명세와 예시를 먼저 고정하고, 오류 응답은 안정된 `code`와 `requestId`로 구분합니다.**

- **행위자 소유권은 검증된 principal에서만 읽음**<br>요청 body의 `ownerId`나 `userId`를 신뢰하지 않습니다.
- **입력 형식은 `web`에서, 상태와 권한과 불변 조건은 `application`과 `domain`에서도 검증함**
- **서버 기본 시간대에 의존하지 않음**<br>날짜만 있는 값은 ISO `LocalDate`로, 시각이 있는 값은 명시적 시간대 또는 UTC `Instant`로 처리합니다.
- **목록 API는 정렬 기준과 페이지 범위를 고정함**<br>정렬 기준, 동률 처리 키, 최대 페이지 크기, `hasMore` 같은 다음 페이지 표시를 정하고, 제한 없는 전체 조회를 제공하지 않습니다.
- **오류 응답에는 `code`와 `requestId`를 넣고 내부 상세 정보는 제외함**<br>입력 검증 오류에는 `fieldErrors`를 함께 반환하고, 예외 stack trace, SQL, 토큰, 민감한 본문은 응답에 포함하지 않습니다.

```json
{
  "code": "INVALID_REQUEST",
  "message": "입력 형식을 확인해 주세요.",
  "requestId": "req_01J9X7K2M8N4P6Q8R0S2T4V6W8",
  "fieldErrors": [
    {
      "field": "dueDate",
      "reason": "ISO_DATE_REQUIRED"
    }
  ]
}
```

- **성공한 빈 결과, 조회 실패, 저장 미적용 확정, 결과 불명을 서로 다른 응답으로 구분함**<br>클라이언트가 재시도 가능 여부와 복구 화면을 HTTP 상태 코드와 `code`만으로 판별할 수 있어야 합니다.

## 3. 멱등성, SQL 안전성과 마이그레이션

**모든 SQL 값은 parameter binding으로 전달하고, 동적 SQL 구조는 고정 allowlist로만 매핑하며, 공유 환경에 적용한 migration 파일은 수정하지 않습니다.** 단일 `outer transaction`과 `lifecycle guard` 실행 순서는 [트랜잭션과 동시성](000-architecture.md#5-트랜잭션과-동시성)을 따릅니다.

- **같은 의도의 재시도는 같은 `Idempotency-Key`를 사용함**<br>내용이나 전제 조건을 바꾼 요청은 새 키를 보내고, 영수증 기록이 없다는 사실만으로 미저장을 단정하지 않습니다.
- **상태 변경은 목표 값과 현재 `revision`으로 요청함**<br>toggle 명령을 재전송하는 비멱등 방식 대신 목표 상태와 기대 `revision`을 받아 조건부 갱신합니다.
- **SQL 값은 parameter binding으로 넘기고 정렬과 구조 입력은 allowlist로 제한함**<br>조회 권한, 삭제 조건, 집계 쿼리에 같은 조건을 적용하며, `ORDER BY`처럼 바인딩할 수 없는 SQL 조각은 enum이나 고정 allowlist 맵으로만 변환합니다.

```kotlin
// 동적 정렬은 enum allowlist로 고정된 SQL 조각에만 매핑하고, 값은 반드시 바인딩한다.
enum class ItemSort(val orderBySql: String) {
    UPDATED_DESC("updated_at DESC, id DESC"),
    CREATED_ASC("created_at ASC, id ASC"),
}

fun findVisibleItems(ownerId: UUID, sort: ItemSort, limit: Int): List<ItemRow> {
    val boundedLimit = limit.coerceIn(1, 100)
    val sql = """
        SELECT id, title, revision, updated_at
        FROM items
        WHERE owner_id = :ownerId
          AND deleted_at IS NULL
        ORDER BY ${sort.orderBySql}
        LIMIT :limit
    """.trimIndent()

    return jdbcClient.sql(sql)
        .param("ownerId", ownerId)
        .param("limit", boundedLimit)
        .query(::mapItemRow)
        .list()
}
```

- **유일성과 경합은 DB `UNIQUE` 제약으로도 보장함**<br>애플리케이션 검증만으로 유일성을 보장하지 않고 DB 제약과 함께 둡니다.
- **migration은 새 파일로만 추가함**<br>이미 공유 환경에 적용된 migration은 수정하지 않고, 파괴적 변경과 backfill은 [무중단 스키마 변경 6단계](000-architecture.md#7-비동기-작업-무중단-db-변경-schema-호환성)에 따라 진행합니다.

## 4. 보안과 운영 설정

**정의하지 않은 HTTP 경로는 기본 거부로 두고, 비밀 값은 저장소에 커밋하지 않으며, 모든 외부 호출과 로그는 상한과 제외 대상을 명시합니다.**

- **정의하지 않은 경로는 거부하고 노출 endpoint와 bind 주소를 설정에 명시함**<br>더미 계정이나 공용 개발 토큰으로 인증을 우회하지 않으며, health endpoint는 내부 버전이나 연결 문자열 같은 민감한 정보를 반환하지 않습니다.
- **설정과 비밀을 분리하고 비밀은 커밋하지 않음**<br>자격 증명, 토큰, 개인 데이터, 로컬 `.env`를 커밋하지 않으며, 운영 프로파일에서 개발용 기본 자격으로 실행되지 않게 차단합니다.
- **외부 HTTP 호출에는 timeout과 재시도 예산을 설정함**<br>재시도는 중복 처리 계약, 최대 횟수, 전체 제한 시간과 함께 정의합니다.
- **로그는 사건, `requestId`, 결과 `code` 중심으로 남기고 민감 정보는 제외함**<br>사용자 본문, bearer 토큰, 공급자 토큰, 인증 code는 기본 로그에 기록하지 않으며, 본문을 출력하는 디버그 로깅은 운영 기본값으로 켜지 않습니다.
- **카디널리티가 무제한인 식별자를 metric label로 쓰지 않음**<br>회원 ID나 리소스 ID처럼 값이 계속 늘어나는 식별자를 metric label에 넣지 않습니다.
- **외부에서 전달받은 `requestId`는 길이와 형식을 검증함**<br>허용 형식이 아니거나 비어 있으면 서버에서 새 ID를 생성합니다.

## 5. 테스트와 품질 기준

**DB 경합과 SQL 동작은 mock이나 H2 대신 실제 PostgreSQL에서 검증하고, 구현 호출 복제가 아니라 권한 누출, 중복 저장, 경합, 실패 결과를 확인합니다.** 테스트 이름과 본문 형식은 [테스트 작성 규칙](../../conventions/rules/testing.md)을 따릅니다.

| 테스트 종류 | 검증 대상 |
| --- | --- |
| 순수 단위 | 상태 전이, 권한 조건 조합 표(truth table), 값과 날짜의 불변 조건 |
| web, security | 실제 filter chain, 요청 검증, 오류 매핑, 미노출 endpoint 차단 |
| 아키텍처 | 허용된 `api` 참조, 순환 의존, 계층 간 참조 제한 |
| PostgreSQL 통합 | migration, SQL projection, `UNIQUE` 제약, 조건부 갱신, 잠금, 응답 유실 재시도 |
| 소비와 시나리오 | 인증에서 저장과 재조회까지, 권한 회수, 계정 전환, 탈퇴 흐름 |

- **DB 경합과 SQL 계약은 실제 PostgreSQL로 검증함**<br>저장소 mock만으로 경합을 검증했다고 보고하지 않으며, H2 결과를 PostgreSQL 동작의 근거로 쓰지 않습니다.
- **구현 호출이 아니라 관측 가능한 결과를 검증함**<br>[T-01](../../conventions/rules/testing.md)에 따라 시각, UUID, 외부 연동은 주입 경계로 두어 테스트를 반복 가능하게 유지하고, 권한 누출과 중복 저장과 실패 결과를 검증합니다.
- **아키텍처 검사는 실제 코드가 있는 범위만 통과 근거로 씀**<br>아직 클래스가 없는 빈 패키지에 대해 ArchUnit 규칙이 통과한 것을 해당 기능의 경계 검증으로 취급하지 않습니다.
- **원격 CI 결과는 로컬 실행과 별도로 확인함**<br>테스트 커버리지 수치만으로 완료를 판정하지 않습니다.

## 6. 리뷰와 구조 예외

**정책이 확정되지 않은 항목은 추측해 구현하지 않고, 구조 예외는 PR 본문과 코드에 이유와 남은 제약을 함께 기록합니다.**

- **구현 전에 미확정 정책을 먼저 확인함**<br>모호한 정책을 임의 기본값이나 방어 분기로 처리하지 않습니다([P-03](../../principles/README.md)).
- **구조 예외는 이유와 남은 제약을 PR과 코드에 명시함**<br>기능 경계를 우회하는 공통 패키지나 정적 검사 제외 규칙을 편의로 추가하지 않습니다.
- **PR 본문에는 문제와 결과, 바꾼 계약과 데이터와 경계, 실행한 테스트, 남은 제약을 적음**
