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

HTTP runtime과 DB migration CLI는 실행 파일과 DB 자격을 분리합니다.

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

- **도메인 정책은 시스템 시계를 읽거나 DB를 수정하지 않음**<br>예를 들어 세션 수명 정책(`SessionLifetimePolicy`)은 잠금으로 읽은 세션 사실과 현재 시각을 입력받아 만료 여부와 사유만 계산해 반환합니다. 표시용 만료 시각과 로그인 검증도 같은 순수 계산을 써서 기준이 어긋나지 않게 합니다.
- **순수 정책의 판정과 실제 변경 커밋을 같은 뜻으로 다루지 않음**<br>만료 판정에 따른 DB 폐기 기록, 푸시 토큰 정리, 커밋 후 오류 반환 같은 부수효과는 트랜잭션 실행 경계가 소유합니다.
- **외부 입력과 DB 경계에서 타입을 검증한 뒤 내부로 넘김**<br>JDBC 경계에서는 typed getter로 필수 UUID, `Instant`, `Long` 값을 확인하고, 필수 값이 비면 무결성 오류로 처리하며 선택값만 nullable로 유지합니다.
- **선언형은 모든 서버 코드를 Flow나 WebFlux로 바꾼다는 뜻이 아님**<br>Spring MVC와 blocking JDBC 기반 서버에서는 HTTP 요청과 트랜잭션 범위를 유지하며, 쓰기 작업을 재수집 가능한 스트림의 부수효과로 만들지 않습니다. 쓰는 곳이 하나뿐인 작업을 위해 범용 실행기, 공통 상태기계, 새 Gradle 모듈을 먼저 만들지 않습니다.

## 4. 기능 의존과 데이터 소유

기능 간 협력은 순환 없는 단방향 그래프를 유지하고, 허용 간선을 ArchUnit 테스트로 고정합니다. 아래는 계정(`identity`), 핵심 리소스(`content`), 관계(`people`), 안전(`safety`), 정리 조정(`maintenance`) 다섯 기능을 둔 예시입니다.

```mermaid
flowchart TD
  Maintenance["maintenance 정리 조정"] --> Identity["identity.api"]
  Maintenance --> Content["content.api"]
  Maintenance --> People["people.api"]
  Maintenance --> Safety["safety.api"]
  People --> Content
  People --> Identity
  Content --> Identity
  Safety --> Identity
```

- **기반 도메인(`identity`)은 다른 기능을 호출하지 않음**
- **모든 기능을 호출하는 중앙 `access-policy` 모듈을 두지 않음**<br>권한 판정은 해당 리소스를 소유한 기능의 순수 정책과 읽기 SQL이 계정, 관계, 차단 사실을 입력받아 계산해 순환 의존을 막습니다.
- **기능 사이 쓰기는 소유 기능의 `api`로만 함**<br>다른 기능의 테이블에 직접 쓰거나 내부 repository와 원문 자격에 접근하지 않습니다.
- **읽기 전용 projection의 교차 read join은 명시적 예외로 검토함**<br>현재 권한과 본문을 같은 DB snapshot에서 평가해야 하는 읽기 adapter는 소유 담당과 함께 SQL과 migration을 검토하고 실제 DB 테스트로 검증합니다.

## 5. 트랜잭션과 동시성

변경 command의 트랜잭션은 application use case가 시작하고 커밋하며, 기능 API 호출마다 독립 트랜잭션을 만들지 않습니다.

```text
현재 인증 주체 확인
-> outer transaction 시작
-> lifecycle guard로 대상 계정 ID 정렬, 중복 제거, 행 잠금, ACTIVE 재검사
-> 같은 요청 키의 idempotency receipt 확인
-> 신규 요청에만 현재 정책, revision, 소유권 검사
-> 소유 기능의 변경과 결과 receipt 함께 커밋
```

- **lifecycle guard는 호출한 쪽의 트랜잭션 안에서만 실행함**<br>`MANDATORY` 전파 설정으로 검사하고 이 경계에서 `REQUIRES_NEW`를 쓰지 않습니다([Spring 트랜잭션 전파](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/tx-propagation.html)).
- **여러 행을 잠글 때는 항상 정렬된 식별자 순서로 잠금**<br>교착 상태를 막고, 같은 계정의 쓰기 직렬화 비용을 감수하되 외부 HTTP, 파일 I/O, 대량 정리, 사용자 대기를 잠금 안에 두지 않습니다.
- **토큰 갱신과 폐기처럼 실패 기록을 남겨야 하는 인증 흐름은 트랜잭션 커밋 뒤 오류로 변환함**<br>잠금, 재사용 확인, 자격 검증, 상태 확인, 토큰 교체 순서를 지키고, 폐기 결과를 값으로 반환해 커밋한 뒤 HTTP 오류로 넘깁니다.
- **새 조회는 primary DB의 현재 조건을 적용함**<br>권한을 확인한 뒤 다른 snapshot에서 본문을 가져오는 방식에 의존하지 않고, receipt 재조회도 현재 인증과 세션을 다시 확인한 뒤 과거 본문 없이 결과 메타데이터만 반환합니다.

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

- **다중 worker는 짧은 claim 트랜잭션과 lease token으로 작업을 선점함**<br>잠금을 해제한 뒤 처리하고, 실패나 충돌로 재실행해도 같은 결과가 되게 만들며, 이전 worker가 새 claim을 덮어쓰지 않게 token을 검사합니다.
- **`SKIP LOCKED`는 job claim에만 씀**<br>일반 권한 조회의 일관성 문제를 해결하는 데 쓰지 않습니다.
- **외부 발송에는 outbox와 수신 측 중복 처리를 함께 설계함**
- **runtime DML 자격과 migrator DDL 자격을 분리함**<br>migration CLI는 `migrate`와 `validate`만 실행하고 종료하며, HTTP runtime은 startup Flyway를 끄고 DDL 자격을 받지 않습니다.

DB 변경은 다음 6단계 순서로 진행합니다.

1. expand
2. 호환 앱 배포
3. 작은 backfill
4. constraint 검증
5. 구버전 제거
6. contract

- **migration 전에 lock, 오래된 트랜잭션, 실행계획을 확인함**
- **앱 rollback과 DB down migration을 같은 작업으로 보지 않음**<br>실제 운영 검증 전에는 무중단이나 복구 시간을 보장하지 않습니다.
- **schema 호환성 표로 runtime과 DB 계약을 맞춤**<br>DB의 호환성 테이블에 지원하는 runtime 계약 버전을 기록하고, runtime은 `SELECT` 권한만으로 자기 계약 버전이 범위 안에 있는지 검사해 범위 밖이거나 테이블 접근에 실패하면 readiness를 503으로 내립니다.
- **readiness는 실제 DB 연결을 포함하고 liveness는 외부 DB를 포함하지 않음**<br>background worker의 지연과 실패는 readiness가 아니라 별도 지표, 경보, worker health로 구분합니다.

## 8. 기능 PR에서 확인할 것

- **다른 기능은 허용한 `api`만 import하고 기능 의존에 순환이 없음**
- **`domain`과 `api`가 프레임워크에 의존하지 않고 `web`이 `infrastructure`를 직접 참조하지 않음**
- **금지 의존을 넣은 테스트 fixture로 경계 검사가 실제로 실패를 찾는지 확인함**
- **DB를 붙이면 migration, 현재 권한 projection, 조건부 갱신, receipt, 잠금 경합을 실제 PostgreSQL에서 검증함**
- **포맷, 정적 검사, 테스트, 실행 JAR 생성 중 하나라도 CI에서 실패하면 병합 전에 고침**
