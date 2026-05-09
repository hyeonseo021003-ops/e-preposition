/**
 * Cutaway sim: car → lobby (optional align), walk, board, close, ride up, open at dest.
 */
(function () {
  const canvas = document.getElementById("c");
  const ctx = canvas.getContext("2d");
  const W = 960;
  const H = 640;
  const floorH = 24;
  const shaftLeft = 420;
  const shaftW = 70;
  const carH = 20;
  const baseY = H - 60;
  const doorX0 = shaftLeft - 8;
  const doorX1 = shaftLeft + shaftW + 8;
  const cabinCx = shaftLeft + shaftW / 2;

  let numFloors = 20;
  let lobby = 1;

  function floorToY(fl) {
    return baseY - (fl - lobby) * floorH;
  }

  const Ph = {
    CAR_TO_LOBBY: "CAR_TO_LOBBY",
    PERSON_WALK: "PERSON_WALK",
    ALIGN_LOBBY: "ALIGN_LOBBY",
    OPEN_BOARD: "OPEN_BOARD",
    CLOSE_LOBBY: "CLOSE_LOBBY",
    RIDE_UP: "RIDE_UP",
    OPEN_DEST: "OPEN_DEST",
    END: "END",
  };

  let scenario = null;
  let phase = Ph.PERSON_WALK;
  let tPhase = 0;
  let doorOpen = false;
  let personInCar = false;
  let carFloor = 1;
  let personX = 80;
  let destHighlight = 1;
  let durCar = 1;
  let durWalk = 1;
  let durAlign = 0.5;
  let durClose = 0.35;
  let durRide = 1.5;
  let durDestOpen = 1;
  let startFloor = 1;
  let lobbyTarget = 1;
  let alignStart = 1;
  let needsAlign = false;
  let destFloor = 2;
  let chosenCarId = null;
  let lastTs = 0;
  let raf = 0;
  /** Requested log line (fallback if API omits meta). */
  let fallbackEventIndex = 0;

  function finiteDur(v, fallback) {
    const n = Number(v);
    return Number.isFinite(n) && n > 0 ? n : fallback;
  }

  function loadScenario(data, requestedIndex) {
    scenario = data;
    fallbackEventIndex = Number.isFinite(Number(requestedIndex)) ? Number(requestedIndex) : 0;
    numFloors = data.num_floors || 20;
    lobby = data.lobby || 1;
    const a = data.animation && typeof data.animation === "object" ? data.animation : {};
    destHighlight = data.event && data.event.floor != null ? data.event.floor : 1;
    durCar = finiteDur(a.dur_car_sec, 1.0);
    durWalk = finiteDur(a.dur_walk_sec, 1.0);
    durAlign = finiteDur(a.dur_align_sec, 0.5);
    durClose = finiteDur(a.dur_close_sec, 0.35);
    durRide = finiteDur(a.dur_ride_sec, 1.5);
    durDestOpen = finiteDur(a.dur_dest_open_sec, 1.0);
    startFloor = Number.isFinite(Number(a.start_floor)) ? Number(a.start_floor) : 1;
    alignStart = Number.isFinite(Number(a.align_start_floor)) ? Number(a.align_start_floor) : lobby;
    needsAlign = !!a.needs_align;
    lobbyTarget = Number.isFinite(Number(a.lobby)) ? Number(a.lobby) : lobby;
    const df = parseInt(String(a.dest_floor), 10);
    destFloor = Number.isFinite(df) && df >= 1 ? df : Math.max(2, lobby + 1);
    chosenCarId = a.chosen_car_id != null ? a.chosen_car_id : null;
    phase = a.phase0 || Ph.PERSON_WALK;
    if (phase === Ph.CAR_TO_LOBBY) {
      carFloor = startFloor;
    } else {
      carFloor = alignStart;
    }
    tPhase = 0;
    doorOpen = false;
    personInCar = false;
    personX = 80;
    lastTs = performance.now() / 1000;
  }

  function drawFrame() {
    const now = performance.now() / 1000;
    const dt = Math.min(0.05, now - lastTs);
    lastTs = now;

    if (phase === Ph.CAR_TO_LOBBY) {
      tPhase += dt;
      const u = Math.min(1, tPhase / durCar);
      carFloor = startFloor + (lobbyTarget - startFloor) * u;
      if (u >= 1) {
        phase = Ph.PERSON_WALK;
        tPhase = 0;
        doorOpen = false;
      }
    } else if (phase === Ph.PERSON_WALK) {
      tPhase += dt;
      const u = Math.min(1, tPhase / durWalk);
      personX = 80 + (doorX0 - 40 - 80) * u;
      if (u >= 1) {
        phase = needsAlign ? Ph.ALIGN_LOBBY : Ph.OPEN_BOARD;
        tPhase = 0;
      }
    } else if (phase === Ph.ALIGN_LOBBY) {
      tPhase += dt;
      const u = Math.min(1, tPhase / durAlign);
      carFloor = alignStart + (lobbyTarget - alignStart) * u;
      if (u >= 1) {
        carFloor = lobbyTarget;
        phase = Ph.OPEN_BOARD;
        tPhase = 0;
      }
    } else if (phase === Ph.OPEN_BOARD) {
      doorOpen = true;
      tPhase += dt;
      if (tPhase > 1.2) {
        phase = Ph.CLOSE_LOBBY;
        tPhase = 0;
      }
    } else if (phase === Ph.CLOSE_LOBBY) {
      doorOpen = false;
      tPhase += dt;
      if (tPhase > 0.12) personInCar = true;
      if (tPhase >= durClose) {
        phase = Ph.RIDE_UP;
        tPhase = 0;
      }
    } else if (phase === Ph.RIDE_UP) {
      personInCar = true;
      tPhase += dt;
      const u = Math.min(1, tPhase / durRide);
      carFloor = lobbyTarget + (destFloor - lobbyTarget) * u;
      if (u >= 1) {
        carFloor = destFloor;
        phase = Ph.OPEN_DEST;
        tPhase = 0;
      }
    } else if (phase === Ph.OPEN_DEST) {
      personInCar = true;
      doorOpen = true;
      tPhase += dt;
      if (tPhase >= durDestOpen) {
        phase = Ph.END;
        tPhase = 0;
      }
    } else if (phase === Ph.END) {
      personInCar = true;
      doorOpen = true;
    }

    ctx.fillStyle = "#202433";
    ctx.fillRect(0, 0, W, H);

    for (let fl = 1; fl <= numFloors; fl++) {
      const y = floorToY(fl);
      ctx.strokeStyle = fl === lobby ? "#5a7890" : "#373e4a";
      ctx.beginPath();
      ctx.moveTo(shaftLeft - 120, y);
      ctx.lineTo(shaftLeft + shaftW + 160, y);
      ctx.stroke();
      ctx.fillStyle = "#c8d0dc";
      ctx.font = "14px system-ui, sans-serif";
      ctx.fillText(String(fl), shaftLeft - 112, y - 2);
    }

    const shaftTop = floorToY(numFloors);
    const shaftBot = floorToY(lobby);
    ctx.strokeStyle = "#464a58";
    ctx.lineWidth = 2;
    ctx.strokeRect(shaftLeft, shaftTop, shaftW, shaftBot - shaftTop);

    const cy = floorToY(carFloor) - carH / 2;
    ctx.fillStyle = "#c85a46";
    ctx.fillRect(shaftLeft + 6, cy, shaftW - 12, carH);

    const doorColor = doorOpen ? "#78c896" : "#a0aab8";
    ctx.fillStyle = doorColor;
    ctx.fillRect(doorX0, cy - 4, 6, carH + 8);
    ctx.fillRect(doorX1 - 6, cy - 4, 6, carH + 8);

    const panelX = shaftLeft + shaftW + 30;
    ctx.fillStyle = "#2d3038";
    const panelH = Math.min(420, numFloors * 18);
    ctx.fillRect(panelX, 120, 56, panelH);
    const btnLit =
      phase === Ph.OPEN_BOARD ||
      phase === Ph.CLOSE_LOBBY ||
      phase === Ph.RIDE_UP ||
      phase === Ph.OPEN_DEST ||
      phase === Ph.END;
    for (let fl = numFloors; fl >= 1; fl--) {
      const py = 120 + (numFloors - fl) * 18;
      const lit = fl === destHighlight && btnLit;
      ctx.beginPath();
      ctx.arc(panelX + 28, py + 8, 6, 0, Math.PI * 2);
      ctx.fillStyle = lit ? "#ffdc50" : "#8c919d";
      ctx.fill();
    }

    let px;
    let py;
    if (personInCar) {
      px = cabinCx;
      py = floorToY(carFloor) - 18;
    } else {
      px = personX;
      py = floorToY(lobby) - 18;
    }
    ctx.fillStyle = "#f0c8a0";
    ctx.beginPath();
    ctx.arc(px, py, 12, 0, Math.PI * 2);
    ctx.fill();

    if (scenario) {
      const e = scenario.event;
      const s = scenario.sched;
      const m = scenario.meta && typeof scenario.meta === "object" ? scenario.meta : {};
      const idx =
        Number.isFinite(Number(m.event_index))
          ? Number(m.event_index)
          : Number.isFinite(Number(scenario.event_index))
            ? Number(scenario.event_index)
            : fallbackEventIndex;
      const tot =
        Number.isFinite(Number(m.total_events))
          ? Number(m.total_events)
          : Number.isFinite(Number(scenario.total_events))
            ? Number(scenario.total_events)
            : null;
      const lines = [
        `로그 #${idx} / 총 ${tot != null ? tot : "?"}건`,
        `Unit ${e.unit_id}  집 층 ${e.floor}  (${e.kind})`,
        `Passive: ${s.passive}  car: ${s.chosen_car_id}`,
        `MA 보행 ${s.predicted_walk_sec.toFixed(1)}s  실제 보행 ${e.travel_time_sec.toFixed(1)}s`,
        `단계: ${phase}`,
      ];
      ctx.fillStyle = "#e6eaf4";
      ctx.font = "600 15px system-ui, sans-serif";
      lines.forEach((line, i) => ctx.fillText(line, 24, 26 + i * 22));
    }

    ctx.fillStyle = "#9aa3b5";
    ctx.font = "13px system-ui, sans-serif";
    ctx.fillText("로비 탑승 → 자기 층까지 상승", 24, H - 24);

    raf = requestAnimationFrame(drawFrame);
  }

  async function boot() {
    const ev = Math.max(0, parseInt(document.getElementById("ev").value || "0", 10));
    const res = await fetch(`/api/scenario?event=${ev}`);
    if (!res.ok) {
      alert("시나리오 로드 실패. data 파일과 서버 실행 경로를 확인하세요.");
      return;
    }
    const data = await res.json();
    loadScenario(data, ev);
    cancelAnimationFrame(raf);
    lastTs = performance.now() / 1000;
    raf = requestAnimationFrame(drawFrame);
  }

  document.getElementById("go").addEventListener("click", boot);
  boot();
})();
