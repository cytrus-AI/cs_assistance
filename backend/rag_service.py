import chromadb
import uuid
import logging
import os

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize ChromaDB (Local persistent)
chroma_client = chromadb.PersistentClient(path="./chroma_db")
collection = chroma_client.get_or_create_collection(name="cs_manual",embedding_function=chromadb.utils.embedding_functions.OpenAIEmbeddingFunction(model_name="text-embedding-3-small",api_key=os.getenv("OPENAI_API_KEY")))

def seed_manual_data():
    """Seeds the vector DB with dummy consultation manual data."""
    if collection.count() > 0:
        logger.info("ChromaDB already seeded.")
        return

    documents = [
        # ===== 고객 서비스 =====
        "반품 규정: 구매 후 7일 이내 무조건 반품 가능. 상품 훼손/사용 시 불가.",
        "환불 절차: 영수증 지참 → 3영업일 내 계좌 입금. 취소 불가 상태 확인 필수.",
        "배송 지연 보상: 3일 이상 지연 시 3,000원 포인트 지급. 7일 이상은 취소 가능.",

        # ===== 회원 혜택 =====
        "회원 가입: 신규 가입 시 10% 할인 쿠폰 + 5,000원 웰컴 포인트 즉시 지급.",
        "포인트 적립: 구매 금액의 1% 포인트 적립. 1,000점 이상부터 사용 가능.",
        "포인트 유효기간: 적립일로부터 1년. 미사용 시 자동 소멸.",

        # ===== AS/보증 =====
        "AS 정책: 구매일로부터 1년 무상 AS. 소비자 과실/인위적 훼손 제외.",
        "교환 정책: 배송 3일 내 상품 불량 시 무료 교환. 고객 과실은 배송비 부담.",

        # ===== 상담 가이드 =====
        "악성 민원: 1차 욕설 경고 → 상담 종료. 2차 재접속 시 블랙리스트 등록.",
        "상담 시간: 평일 09:00~18:00, 주말 10:00~16:00. 공휴일 휴무.",

        # ===== 배송 =====
        "배송 지역: 전국(도서산간 제외). 도서산간은 별도 배송비.",
        "배송 추적: 주문번호+이름으로 택배사 사이트에서 실시간 확인 가능.",

        # ===== 결제 =====
        "결제 수단: 카드/계좌이체/카카오페이/네이버페이. 분할 결제 불가.",
        "결제 취소: 배송 전 100% 환불. 배송 후는 반품 절차 따름.",

        # ===== 기타 =====
        "개인정보 처리: 주문/배송/고객지원 목적. 마케팅 동의 시 프로모션 수신."
        ]

    ids = [str(uuid.uuid4()) for _ in documents]
    metadatas = [{"source": "manual"} for _ in documents]

    collection.add(
    documents=documents,
    ids=ids,
    metadatas=metadatas
    )
    logger.info(f"Seeded {len(documents)} manual items to ChromaDB.")

def search_manual(query_text: str, n_results: int = 2):
    """Searches the manual for relevant information."""
    results = collection.query(
        query_texts=[query_text],
        n_results=n_results
        )
    # results['documents'] is a list of list
    if results['documents']:
        # Deduplicate while preserving order
        unique_docs = list(dict.fromkeys(results['documents'][0]))
        return unique_docs
    return []