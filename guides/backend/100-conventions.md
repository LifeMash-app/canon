# 백엔드 개발 컨벤션

**백엔드 코드는 기능 패키지 안에서 바꾸고, 코드와 테스트, API 계약, migration을 한 변경에서 함께 검토합니다.** 이름, 포맷, 테스트 형식처럼 저장소 전체에 적용하는 규칙은 [개발 컨벤션](../../conventions/README.md)을 따르고, 패키지 경계와 트랜잭션 구조는 [백엔드 아키텍처와 실행 경계](000-architecture.md)를 따릅니다. 이 문서는 Spring Boot와 PostgreSQL 서버를 매일 구현할 때 지키는 Kotlin 코드 스타일, HTTP와 오류 계약, SQL 안전성, 보안, 테스트 기준을 다룹니다.

## 1. 변경 단위와 Kotlin 구현 규칙

한 변경은 사용자 흐름 하나나 기반 문제 하나를 끝내는 크기로 만들고, 검증되지 않은 과거 코드를 구현 템플릿으로 삼지 않습니다. 기능별 5개 패키지 배치와 `api` 접근 규칙은 [물리 구조와 기능 패키지](000-architecture.md#2-물리-구조와-기능-패키지)를 따릅니다.

- **인터페이스는 대체할 구현이나 경계가 있을 때만 둠**<br>외부 경계, 실제로 바꿔 끼우는 구현, 기능 사이 `api` 계약에 필요할 때 두고, 모든 Service에 같은 모양의 ServiceImpl을 만들지 않습니다.
- **DTO는 불변 `data class`로 만들고 변경 가능한 영속 모델은 밖으로 내보내지 않음**<br>의존성은 생성자로 주입하고 필드 주입이나 전역 service locator를 쓰지 않습니다.
- **nullable은 값이 실제로 없을 수 있을 때만 씀**<br>입력 문제를 `!!`나 넓은 `catch`로 숨기지 않고, 의미 있는 값 객체는 불변 조건과 함께 도입합니다.
- **이름과 포맷은 공통 컨벤션과 Kotlin 정적 분석 기준을 따름**<br>이름 표기와 금지 이름은 [N-01, N-07](../../conventions/rules/naming.md), 공통 포맷 규칙은 [S-01, S-02, S-07](../../conventions/rules/static-analysis.md), Kotlin detekt 기준값과 반환 타입 규칙은 [Kotlin 정적 분석 기준](../kotlin/100-static-analysis.md)을 따릅니다.

## 2. HTTP와 오류

공개 API는 버전 경로(`/v1`) 아래에서 자원과 행동에 맞춰 이름을 짓고, OpenAPI 명세와 요청 및 응답 예시를 먼저 고정한 뒤 구현합니다.

- **소유자는 검증된 principal에서 얻음**<br>요청 body의 `ownerId`나 `userId`를 신뢰하지 않습니다.
- **형식은 `web`에서, 상태와 권한과 불변 조건은 `application`과 `domain`에서도 검증함**
- **서버 기본 시간대에 의존하지 않음**<br>날짜만 있는 값은 ISO `LocalDate`로, 시각이 있는 값은 명시적 시간대 또는 UTC `Instant`로 처리합니다.
- **목록은 안정된 순서와 제한된 범위를 가짐**<br>정렬 기준과 동률 처리, 페이지 크기, `hasMore` 같은 다음 페이지 표시를 정하고, 제한 없는 전체 조회를 만들지 않습니다.
- **오류 응답에는 안정된 `code`와 `requestId`를 넣음**<br>입력 검증 오류에는 `fieldErrors`를 함께 넣고, 예외 stack trace, SQL, 토큰, 민감한 본문은 응답에 넣지 않습니다.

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

- **성공한 빈 결과, 조회 실패, 저장 미적용 확정, 결과 불명을 서로 다른 응답으로 구별함**<br>클라이언트가 재시도 가능 여부와 화면 복구 경로를 상태 코드와 `code`만으로 구분할 수 있어야 합니다.

## 3. 멱등성, SQL 안전성과 마이그레이션

단일 outer transaction과 `lifecycle guard` 실행 순서는 [트랜잭션과 동시성](000-architecture.md#5-트랜잭션과-동시성)을 따르고, 구현에서는 아래 요청 계약과 SQL 안전 규칙을 지킵니다.

- **같은 의도의 재시도는 같은 요청 키(`Idempotency-Key`)를 씀**<br>내용이나 전제 조건을 고친 요청은 새 키를 쓰고, 결과 기록이 없다는 것만으로 미저장을 확정하지 않습니다.
- **상태 설정은 값과 `revision`으로 저장함**<br>toggle 명령을 다시 보내는 비멱등 방식에 의존하지 않고, 원하는 목표 상태와 현재 `revision`을 함께 받아 조건부 갱신합니다.
- **SQL 값은 parameter binding으로 넘기고 구조 변경 입력은 allowlist로 제한함**<br>조회 권한, 삭제 조건, 집계에 같은 계약을 적용합니다. `ORDER BY` 컬럼이나 정렬 방향처럼 bind parameter로 넘길 수 없는 SQL 구조는 문자열 보간 대신 enum이나 고정 allowlist 맵으로만 매핑합니다.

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

- **유일성과 경합은 DB 제약으로도 보장함**<br>API 검증과 DB `UNIQUE` 제약을 함께 두고, 프로세스 메모리 검사만으로 유일성을 보장하지 않습니다.
- **migration은 새 파일로만 추가함**<br>공유 환경에 적용한 migration은 고치지 않고, 파괴적 변경과 데이터 backfill은 [무중단 DB 변경 6단계](000-architecture.md#7-비동기-작업-무중단-db-변경-schema-호환성)에 따라 따로 검토합니다.

## 4. 보안과 운영 설정

- **정의하지 않은 경로는 거부하는 것이 기본임**<br>더미 계정이나 공용 개발 토큰으로 인증을 우회하지 않고, health endpoint는 민감한 세부 정보를 반환하지 않으며, 노출하는 endpoint와 bind 주소는 설정에 명시합니다.
- **설정과 비밀을 구분하고 비밀은 커밋하지 않음**<br>자격, 토큰, 개인 데이터, 로컬 `.env`를 커밋하지 않고, 운영에서 개발용 기본 자격으로 대신 실행되지 않게 합니다.
- **외부 HTTP 호출에는 timeout을 둠**<br>재시도는 중복 처리 계약, 횟수, 전체 기한과 함께 설계합니다.
- **로그는 사건, `requestId`, 결과 `code` 중심으로 남김**<br>사용자 본문, bearer와 공급자 토큰, 인증 code는 기본 로그에 넣지 않고, 회원 ID나 리소스 ID처럼 카디널리티가 무제한인 값을 metric label로 쓰지 않습니다. `requestId`를 외부에서 받더라도 길이를 제한해 검증하거나 서버에서 생성합니다. 본문을 남기는 디버그 로깅은 운영 기본값으로 켜지 않습니다.

## 5. 테스트와 품질 기준

테스트 이름과 본문 형식은 [테스트 작성 규칙](../../conventions/rules/testing.md)을 따르고, 종류별로 아래 대상을 검증합니다.

| 종류 | 검증 대상 |
| --- | --- |
| 순수 단위 | 상태 전이, 권한 truth table, 값과 날짜의 불변 조건 |
| web, security | 실제 filter chain, 요청 검증, 오류 매핑, 불필요한 endpoint 비노출 |
| 아키텍처 | 허용한 API 참조, 순환, 층 의존 |
| PostgreSQL 통합 | migration, SQL projection, unique, 조건부 갱신, 트랜잭션과 잠금, 응답 유실 재시도 |
| 소비와 시나리오 | 인증에서 저장과 재조회까지, 권한 회수, 계정 전환, 탈퇴 흐름 |

- **DB 경합은 실제 PostgreSQL로 검증함**<br>저장소 mock만으로 경합을 검증했다고 쓰지 않고, H2 결과를 PostgreSQL 동작의 증거로 삼지 않습니다.
- **결과를 검증함**<br>[T-01](../../conventions/rules/testing.md)에 따라 응답을 만든 구현을 되풀이하지 않고 권한 누출, 중복 저장, 경합, 실패를 검증합니다. 시각, UUID, 외부 연동은 주입할 수 있는 경계로 두어 테스트를 반복할 수 있게 합니다.
- **아키텍처 규칙은 실제 코드에 적용된 범위를 구분해 씀**<br>아직 코드가 없는 패키지에 미리 둔 ArchUnit 규칙을 통과한 것을 그 기능의 경계 검증으로 보지 않습니다.
- **원격 CI 결과는 로컬 통과와 따로 확인함**<br>커버리지 숫자만으로 완료를 판정하지 않습니다.

## 6. 리뷰와 구조 예외

- **구현 전에 아직 정하지 않은 정책이 있는지 확인함**<br>모호한 정책을 추측해 방어 분기로 덮지 않습니다([P-03](../../principles/README.md)).
- **구조 예외는 PR 본문과 코드에 이유와 남은 제약을 명시함**<br>기능 경계를 우회하는 공통 패키지나 자동 검사 제외를 편의로 추가하지 않습니다.
- **PR에는 문제와 결과, 바꾼 계약과 데이터와 경계, 확인한 테스트, 남은 제약을 씀**
