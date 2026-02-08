const API_BASE = "http://localhost:8000";

async function loadReport() {
    try {
        const res = await fetch(`${API_BASE}/api/agent/report`);
        const data = await res.json();

        document.getElementById("reportContent").textContent =
            data.report || "리포트 데이터가 없습니다.";
    } catch (err) {
        document.getElementById("reportContent").textContent =
            "리포트를 불러오는 중 오류가 발생했습니다.";
    }
}

loadReport();
