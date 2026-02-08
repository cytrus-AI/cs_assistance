const recordBtn = document.getElementById('recordBtn');
const summaryBtn = document.getElementById('summaryBtn');
const reportBtn = document.getElementById('reportBtn');
const statusEl = document.getElementById('status');
const endBtn = document.getElementById('endSessionBtn');

let mediaRecorder;
let audioChunks = [];
let isRecording = false;
let currentSessionId = null;


// --- Config ---
// Since we are running frontend and backend separately for POC, we assume backend is at localhost:8000
// Users might open index.html directly (file://) or via a server. 
// Ideally we should proxy but for POC we hit localhost:8000 directly (CORS is enabled).
const API_BASE = 'http://localhost:8000';

// --- Event Listeners ---
recordBtn.addEventListener('click', toggleRecording);
summaryBtn.addEventListener('click', fetchSummary);
//reportBtn.addEventListener('click', fetchReport);
endBtn.onclick = endSession;


if (reportBtn) {
    reportBtn.addEventListener("click", () => {
        window.location.href = "/report.html";
    });
}


// --- Functions ---

async function toggleRecording() {
    if (!isRecording) {
        // Start Recording
        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
            mediaRecorder = new MediaRecorder(stream);
            audioChunks = [];

            mediaRecorder.ondataavailable = (event) => {
                audioChunks.push(event.data);
            };

            mediaRecorder.onstop = sendAudioData;

            mediaRecorder.start();
            isRecording = true;
            recordBtn.textContent = '⏹ 녹음 중단 (분석 시작)';
            recordBtn.classList.add('recording');
            statusEl.textContent = 'Recording...';
        } catch (err) {
            console.error(err);
            alert('마이크 접근 권한이 필요합니다.');
        }
    } else {
        // Stop Recording
        mediaRecorder.stop();
        isRecording = false;
        recordBtn.textContent = '🎤 녹음 시작';
        recordBtn.classList.remove('recording');
        statusEl.textContent = 'Processing...';

        // Stop all tracks to release mic
        mediaRecorder.stream.getTracks().forEach(track => track.stop());
    }
}

async function sendAudioData() {
    const audioBlob = new Blob(audioChunks, { type: 'audio/webm' }); // or audio/wav
    const customerId = document.getElementById('customerId').value;

    const formData = new FormData();
    formData.append('file', audioBlob, 'recording.webm');
    formData.append('customer_id', customerId);
        if (currentSessionId) {
        formData.append('session_id', currentSessionId);
    }

    try {
        const response = await fetch(`${API_BASE}/api/stt`, {
            method: 'POST',
            body: formData
        });
        const data = await response.json();
        currentSessionId = data.session_id;
        console.log("📌 currentSessionId =", currentSessionId);


        
        displayLiveResult(data);
        statusEl.textContent = 'Done.';
    } catch (err) {
        console.error(err);
        statusEl.textContent = 'Error sending data.';
        alert('백엔드 전송 실패. 백엔드 서버(localhost:8000)가 켜져있나요?');
    }
}

function displayLiveResult(data) {
    const container = document.getElementById('liveResult');

    // Manual Refs
    let manualHtml = '<div class="manual-ref" style="background:#fffbeb; border:1px solid #fcd34d;"><strong>📘 관련 사내 규정:</strong><br>';
    if (data.manual_refs && data.manual_refs.length > 0) {
        data.manual_refs.forEach(ref => {
            manualHtml += `<div>• ${ref}</div>`;
        });
    } else {
        manualHtml += '<div>(관련 규정 없음)</div>';
    }
    manualHtml += '</div>';

    // Web Refs (New)
    let webHtml = '<div class="manual-ref" style="background:#eff6ff; border:1px solid #3b82f6; margin-top:5px;"><strong>🌐 웹 검색 정보:</strong><br>';
    if (data.web_refs && data.web_refs.length > 0) {
        data.web_refs.forEach(ref => {
            webHtml += `<div style="margin-bottom:5px;">
                <span style="font-weight:bold;">${ref.title}</span><br>
                <span style="font-size:0.85em; color:#555;">${ref.body.substring(0, 100)}...</span>
            </div>`;
        });
    } else {
        webHtml += '<div>(웹 검색 결과 없음)</div>';
    }
    webHtml += '</div>';

    const html = `
        <div class="chat-bubble">
            <div class="stt-text">🗣 "${data.text}"</div>
            <div style="margin: 10px 0; white-space: pre-line;"><strong>💡 AI 가이드:</strong><br>${data.recommendation}</div>
            ${manualHtml}
            ${webHtml}
        </div>
    `;
    // Prepend to show latest first
    container.innerHTML = html + container.innerHTML;
}

async function endSession() {
    if (!currentSessionId) {
        alert("진행 중인 상담이 없습니다.");
        return;
    }

    await fetch(`${API_BASE}/api/session/end`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: currentSessionId })
    });

    currentSessionId = null;
    isRecording = false;

    // UI 초기화
    document.getElementById("liveResult").innerHTML =
        "<p class='stt-text'>대기 중...</p>";
    statusEl.textContent = "상담 종료됨";

    alert("상담이 종료되었습니다.");
}



async function fetchSummary() {
    const customerId = document.getElementById('customerId').value;
    const container = document.getElementById('summaryResult');
    container.innerHTML = 'Loading...';

    try {
        const response = await fetch(`${API_BASE}/api/agent/summary`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ customer_id: customerId })
        });

        const data = await response.json();
        console.log("🔥 SUMMARY API RESPONSE:", data);

        if (data.error) {
            container.innerHTML = data.error;
            return;
        }

        container.innerHTML = `
            <div class="summary-card">
                <h3>👤 고객 요약 정보</h3>
                <div><strong>ID:</strong> ${data.customer.id}</div>
                <div><strong>이름:</strong> ${data.customer.name}</div>
                <div><strong>상담 횟수:</strong> ${data.customer.total_sessions}회</div>
                <div><strong>최근 상담:</strong> ${data.customer.last_session_at}</div>

                <hr style="margin:10px 0"/>

                <h3>🧠 상담 이력 요약</h3>
                <div style="white-space: pre-line; line-height:1.6;">
                    ${data.raw_summary
                    .split('\n')
                    .map(line => `<div>• ${line.replace(/^-\s*/, '')}</div>`)
                    .join('')}

                </div>
            </div>
        `;
    } catch (err) {
        console.error(err);
        container.innerHTML = 'Error fetching summary.';
    }
}
