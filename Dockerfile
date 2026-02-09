FROM python:3.11-slim

WORKDIR /app

# 시스템 패키지 설치
RUN apt-get update && apt-get install -y gcc g++ && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .

# 1. pip 업그레이드
RUN pip install --no-cache-dir --upgrade pip

# 2. requirements 설치 (이때 setuptools가 멋대로 업그레이드 될 수 있음)
RUN pip install --no-cache-dir -r requirements.txt

# 3. [핵심 해결책] 강제 롤백 (확인사살)
# 다른 패키지들이 뭐라고 하든, 무조건 69.5.1 버전으로 덮어씌웁니다.
RUN pip install --force-reinstall "setuptools==69.5.1"

COPY . .

RUN mkdir -p uploads chroma_data

EXPOSE 8000

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]