import chromadb
import uuid
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize ChromaDB (Local persistent)
chroma_client = chromadb.PersistentClient(path="./chroma_db")
collection = chroma_client.get_or_create_collection(name="cs_manual")

def seed_manual_data():
    """Seeds the vector DB with dummy consultation manual data."""
    if collection.count() > 0:
        logger.info("ChromaDB already seeded.")
        return

    documents = [
        "반품 규정: 구매 후 7일 이내에는 무조건 반품이 가능합니다. 단, 상품 훼손 시 불가능합니다.",
        "환불 절차: 환불은 영수증 지참 시 3영업일 이내 계좌로 입금됩니다.",
        "배송 지연 보상: 3일 이상 배송 지연 시 3000원 포인트를 지급합니다.",
        "회원 가입 혜택: 신규 가입 시 10% 할인 쿠폰을 즉시 지급합니다.",
        "AS 정책: 무상 AS 기간은 구매일로부터 1년입니다. 소비자 과실은 제외됩니다.",
        "악성 민원 대응: 욕설을 하는 고객에게는 1차 경고 후 상담을 즉시 종료할 수 있습니다.",
        "포인트 사용: 적립된 포인트는 1000점 이상부터 현금처럼 사용 가능합니다."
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
