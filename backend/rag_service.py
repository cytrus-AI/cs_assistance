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
        "포인트 사용: 적립된 포인트는 1000점 이상부터 현금처럼 사용 가능합니다.",
        "냉장고 전원 점검: 냉장고 전원이 켜지지 않을 경우 콘센트 연결 상태와 차단기를 확인하고, 다른 콘센트에 연결하여 정상 작동 여부를 점검합니다.",
        "냉장고 온도 점검: 냉장고가 시원하지 않을 경우 온도 설정이 '중' 이상인지 확인하고, 문이 완전히 닫히는지 및 도어 패킹 손상 여부를 점검합니다.",
        "냉장고 성에 점검: 냉동실에 성에가 과도하게 발생한 경우 문 개폐 빈도를 확인하고, 도어 패킹을 청소한 뒤 6시간 이상 전원을 끈 후 재가동합니다.",
        "냉장고 소음 점검: 평소보다 소음이 큰 경우 냉장고 수평 상태와 벽면과의 간격을 확인하고, 내부 선반이나 용기 진동 여부를 점검합니다.",
        "냉장고 누수 점검: 냉장실 하단에 물이 고이는 경우 배수구 막힘 여부를 확인하고, 이물 제거 후에도 증상이 지속되면 AS 접수를 안내합니다.",
        "냉장고 AS 접수 안내: 기본 점검 후에도 동일한 증상이 지속될 경우 제품 모델명과 증상을 확인한 뒤 AS 접수를 진행하며, 무상 AS는 구매일 기준 1년 이내에 적용됩니다."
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
