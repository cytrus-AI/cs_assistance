# AI 상담 도우미 배포 가이드

## 사전 준비사항

### 필수 요구사항
- Docker 및 Docker Compose 설치
- OpenAI API Key
- 최소 2GB RAM, 10GB 디스크 공간

### 환경 변수 설정
`.env` 파일을 프로젝트 루트에 생성하고 다음 내용을 입력하세요:

```bash
# OpenAI API
OPENAI_API_KEY=your_openai_api_key_here

# Database Configuration
DB_HOST=db
DB_PORT=3306
DB_USER=root
DB_PASSWORD=your_secure_password_here
DB_NAME=cs_assistance
```

---

## 배포 방법

### 옵션 1: Docker Compose 사용 (권장)

가장 간단하고 안정적인 방법입니다.

```bash
# 1. 프로젝트 디렉토리로 이동
cd /home/minhu/workplace/cs_assistance

# 2. .env 파일 확인 (위의 환경 변수 설정 참고)

# 3. Docker Compose로 빌드 및 실행
docker-compose up -d --build

# 4. 로그 확인
docker-compose logs -f app

# 5. 접속
# 브라우저에서 http://localhost:8000 접속
```

**서비스 관리 명령어:**
```bash
# 중지
docker-compose stop

# 재시작
docker-compose restart

# 완전 삭제 (데이터 포함)
docker-compose down -v
```

---

### 옵션 2: 수동 배포 (Linux 서버)

Docker 없이 직접 배포하는 방법입니다.

#### 1. MariaDB 설치 및 설정
```bash
sudo apt-get update
sudo apt-get install mariadb-server

# DB 생성
sudo mysql -u root -p
CREATE DATABASE cs_assistance;
exit;
```

#### 2. Python 환경 설정
```bash
# Python 3.12 설치 확인
python3 --version

# 가상환경 생성
python3 -m venv venv
source venv/bin/activate

# 의존성 설치
pip install -r requirements.txt
```

#### 3. 환경 변수 설정
`.env` 파일을 생성하고 위의 환경 변수를 입력합니다.

#### 4. 서버 실행
```bash
# 개발 모드
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload

# 프로덕션 모드 (Gunicorn 사용)
pip install gunicorn
gunicorn backend.main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
```

#### 5. Systemd 서비스 등록 (선택사항)
`/etc/systemd/system/cs-assistant.service` 파일 생성:

```ini
[Unit]
Description=AI CS Assistant
After=network.target

[Service]
Type=simple
User=minhu
WorkingDirectory=/home/minhu/workplace/cs_assistance
Environment="PATH=/home/minhu/workplace/cs_assistance/venv/bin"
ExecStart=/home/minhu/workplace/cs_assistance/venv/bin/gunicorn backend.main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
Restart=always

[Install]
WantedBy=multi-user.target
```

서비스 시작:
```bash
sudo systemctl daemon-reload
sudo systemctl enable cs-assistant
sudo systemctl start cs-assistant
sudo systemctl status cs-assistant
```

---

## 프로덕션 배포 체크리스트

### 보안
- [ ] `.env` 파일이 `.gitignore`에 포함되어 있는지 확인
- [ ] 강력한 DB 비밀번호 설정
- [ ] HTTPS 적용 (Nginx/Caddy 리버스 프록시 사용)
- [ ] CORS 설정 검토 (`backend/main.py`)

### 성능
- [ ] Gunicorn worker 수 조정 (CPU 코어 수 * 2 + 1 권장)
- [ ] ChromaDB 데이터 백업 설정
- [ ] 로그 로테이션 설정

### 모니터링
- [ ] 서버 상태 모니터링 도구 설정
- [ ] 에러 로그 수집 및 알림 설정
- [ ] API 응답 시간 모니터링

---

## 문제 해결

### 포트 충돌
```bash
# 8000번 포트를 사용 중인 프로세스 확인
sudo lsof -i :8000

# 프로세스 종료
sudo kill -9 <PID>
```

### DB 연결 실패
```bash
# MariaDB 상태 확인
sudo systemctl status mariadb

# 연결 테스트
mysql -h localhost -u root -p
```

### CrewAI 응답 느림
- OpenAI API 키가 유효한지 확인
- 네트워크 연결 상태 확인
- Crew의 `verbose` 설정을 `False`로 변경하여 로그 줄이기

---

## 클라우드 배포 (AWS/GCP/Azure)

### AWS EC2 예시
1. EC2 인스턴스 생성 (Ubuntu 22.04, t3.medium 이상)
2. 보안 그룹에서 8000번 포트 개방
3. SSH 접속 후 위의 "옵션 2: 수동 배포" 절차 진행
4. (선택) Elastic IP 할당
5. (선택) Application Load Balancer + Auto Scaling 구성

### 도메인 연결
Nginx를 리버스 프록시로 사용:

```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

---

## 추가 리소스

- [FastAPI 공식 문서](https://fastapi.tiangolo.com/)
- [CrewAI 공식 문서](https://docs.crewai.com/)
- [Docker 공식 문서](https://docs.docker.com/)
