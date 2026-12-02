(function () {
    'use strict';

    const gameArea = document.getElementById('game-area');
    const world = document.getElementById('world');
    const tower = document.getElementById('tower-container');
    const currentCake = document.getElementById('current-cake');
    const scoreEl = document.getElementById('score');
    const pointsEl = document.getElementById('points');
    const attemptsEl = document.getElementById('attempts');
    const attemptsHudEl = document.getElementById('attempts-hud');
    const balanceEl = document.getElementById('balance');
    const gameMessage = document.getElementById('game-message');
    const overlay = document.getElementById('overlay');
    const overlayTitle = document.getElementById('overlay-title');
    const overlayText = document.getElementById('overlay-text');
    const startBtn = document.getElementById('start-btn');
    const finishBtn = document.getElementById('finish-btn');
    const csrfToken = document.querySelector('#game-csrf-token [name=csrfmiddlewaretoken]').value;
    const startUrl = gameArea.dataset.startUrl;
    const finishUrl = gameArea.dataset.finishUrl;

    const CAKE_W = 100; // Базовая ширина
    const CAKE_H = 30;
    const TOP_H = 38;
    const SPEED_MIN = 180;
    const SPEED_MAX = 450; // Чуть увеличил максимальную скорость
    const SPEED_STEP = 15;  // И ускорение
    const CAMERA_TRIGGER = 0.6;

    const LAYER_TYPES = ['layer-sponge', 'layer-choco', 'layer-cream', 'layer-berry'];

    const state = {
        playing: false,
        attemptsLeft: Number(attemptsEl.textContent),
        dailyPoints: Number(pointsEl.textContent),
        attemptId: null,
        pendingScore: null,
        pendingWon: false,
        reserving: false,
        submitting: false,
        score: 0,
        cakes: [],
        direction: 1,
        cakeX: 0,
        speed: SPEED_MIN,
        lastTime: 0,
        rafId: null,
        nextBottomPx: 0,
        currentType: LAYER_TYPES[0],
        cameraOffset: 0,
    };

    function getAreaWidth() { return gameArea.clientWidth; }
    function getAreaHeight() { return gameArea.clientHeight; }

    function baseBottomPx() { return 0; }

    function randomLayer() {
        return LAYER_TYPES[Math.floor(Math.random() * LAYER_TYPES.length)];
    }

    function applyCamera() {
        world.style.transform = `translateY(${state.cameraOffset}px)`;
    }

    function updateCamera() {
        if (state.cakes.length === 0) return;

        const top = state.cakes[state.cakes.length - 1];
        const towerTopPx = top.bottomPx + top.height;
        const safeLine = getAreaHeight() * CAMERA_TRIGGER;
        const desiredOffset = Math.max(0, towerTopPx - safeLine);

        if (Math.abs(desiredOffset - state.cameraOffset) > 5) {
            state.cameraOffset = desiredOffset;
            applyCamera();
        }
    }

    function updateAttempts(value) {
        state.attemptsLeft = value;
        attemptsEl.textContent = value;
        attemptsHudEl.textContent = value;
    }

    async function reserveAttempt() {
        if (state.attemptsLeft <= 0 || state.reserving) return;

        state.reserving = true;
        startBtn.disabled = true;
        gameMessage.textContent = '';
        try {
            const response = await fetch(startUrl, {
                method: 'POST',
                headers: { 'X-CSRFToken': csrfToken },
                credentials: 'same-origin',
            });
            const result = await response.json();
            if (!response.ok) throw new Error(result.error || 'Не удалось начать игру.');

            state.attemptId = result.attempt_id;
            updateAttempts(result.attempts_remaining);
            startBtn.classList.add('hidden');
            beginGame();
        } catch (error) {
            gameMessage.textContent = error.message;
            if (error.message.includes('попытки')) {
                updateAttempts(0);
                startBtn.classList.add('hidden');
            }
        } finally {
            state.reserving = false;
            startBtn.disabled = false;
        }
    }

    function beginGame() {
        if (!state.attemptId) return;
        tower.innerHTML = '';
        state.cakes = [];
        state.score = 0;
        state.direction = 1;
        state.cameraOffset = 0;
        applyCamera();
        scoreEl.textContent = '0';
        overlay.classList.add('hidden');
        finishBtn.classList.remove('hidden');
        currentCake.classList.add('hidden');

        spawnCake();
    }

    function spawnCake() {
        const width = getAreaWidth();
        state.speed = Math.min(SPEED_MAX, SPEED_MIN + state.score * SPEED_STEP);

        if (state.direction === 1) state.cakeX = 0;
        else state.cakeX = width - CAKE_W; // Пока ставим на весь экран для спавна

        if (state.cakes.length === 0) {
            state.nextBottomPx = baseBottomPx();
        } else {
            const prev = state.cakes[state.cakes.length - 1];
            state.nextBottomPx = prev.bottomPx + prev.height;
        }

        state.currentType = randomLayer();

        // === НОВОЕ: Размер летящего тортика зависит от предыдущего ===
        let currentW = CAKE_W;
        if (state.cakes.length > 0) {
            const prev = state.cakes[state.cakes.length - 1];
            currentW = prev.width; // Берем ширину предыдущего!
            // Ставим его на край экрана с учетом его новой ширины
            if (state.direction === 1) state.cakeX = 0;
            else state.cakeX = width - currentW;
        }

        // Сохраняем ширину в стейт, чтобы она была доступна при остановке
        state.currentW = currentW;

        currentCake.className = 'cake ' + state.currentType;
        currentCake.style.width = state.currentW + 'px';
        currentCake.style.height = CAKE_H + 'px';
        currentCake.style.left = state.cakeX + 'px';
        currentCake.style.bottom = state.nextBottomPx + 'px';
        currentCake.style.clipPath = 'none';

        state.playing = true;
        state.lastTime = performance.now();
        state.rafId = requestAnimationFrame(animate);
    }

    function animate(now) {
        if (!state.playing) return;
        const dt = Math.min(0.05, (now - state.lastTime) / 1000);
        state.lastTime = now;

        state.cakeX += state.speed * state.direction * dt;
        const width = getAreaWidth();

        // Используем state.currentW вместо CAKE_W
        if (state.cakeX <= 0) {
            state.cakeX = 0;
            state.direction = 1;
        } else if (state.cakeX >= width - state.currentW) {
            state.cakeX = width - state.currentW;
            state.direction = -1;
        }

        currentCake.style.left = state.cakeX + 'px';
        state.rafId = requestAnimationFrame(animate);
    }

    function stopCake() {
        if (!state.playing) return;
        state.playing = false;
        cancelAnimationFrame(state.rafId);

        let cakeLeft = state.cakeX;
        let cakeRight = cakeLeft + state.currentW;
        let finalLeft = cakeLeft;
        let finalWidth = state.currentW;
        let isHit = true;

        if (state.cakes.length > 0) {
            const prev = state.cakes[state.cakes.length - 1];
            const prevLeft = prev.left;
            const prevRight = prev.left + prev.width;

            const overlapLeft = Math.max(cakeLeft, prevLeft);
            const overlapRight = Math.min(cakeRight, prevRight);
            const overlapWidth = overlapRight - overlapLeft;

            if (overlapWidth <= 0) {
                isHit = false;
            } else {
                finalLeft = overlapLeft;
                finalWidth = overlapWidth;
            }
        }

        const placed = document.createElement('div');
        placed.className = 'cake placed ' + state.currentType;
        placed.style.height = CAKE_H + 'px';
        placed.style.bottom = state.nextBottomPx + 'px';

        if (isHit) {
            placed.style.width = finalWidth + 'px';
            placed.style.left = finalLeft + 'px';

            state.cakes.push({
                el: placed,
                left: finalLeft,
                width: finalWidth,
                height: CAKE_H,
                bottomPx: state.nextBottomPx,
                type: state.currentType,
            });

            state.score++;
            scoreEl.textContent = state.score;
            updateCamera();

            state.direction *= -1;
            currentCake.classList.add('hidden');
            spawnCake();
        } else {
            placed.style.width = state.currentW + 'px';
            placed.style.left = cakeLeft + 'px';
            placed.style.opacity = '0.4';
            placed.style.filter = 'grayscale(1)';

            endGame(false);
        }

        tower.appendChild(placed);
    }

    // === НОВОЕ: Красивая крыша ===
    function addTopLayer() {
        if (state.cakes.length === 0) return;
        const prev = state.cakes[state.cakes.length - 1];
        const topBottom = prev.bottomPx + prev.height;

        const topEl = document.createElement('div');
        topEl.className = 'cake placed layer-top';

        // Делаем крышу фиксированной ширины (100px), 
        // чтобы она была красивой, даже если башня стала тонкой.
        const topWidth = Math.max(prev.width, 80);
        const topLeft = prev.left + (prev.width / 2) - (topWidth / 2); // Центрируем

        topEl.style.width = topWidth + 'px';
        topEl.style.height = TOP_H + 'px';
        topEl.style.left = topLeft + 'px';
        topEl.style.bottom = topBottom + 'px';

        tower.appendChild(topEl);
    }

    function endGame(won) {
        if (!state.attemptId || state.pendingScore !== null) return;
        state.playing = false;
        cancelAnimationFrame(state.rafId);
        currentCake.classList.add('hidden');
        finishBtn.classList.add('hidden');

        if (won && state.cakes.length > 0) {
            addTopLayer();
        }

        state.pendingScore = state.score;
        state.pendingWon = won;
        overlay.classList.remove('hidden');
        overlayTitle.textContent = 'Сохраняем результат…';
        overlayText.textContent = 'Подожди, пока баллы появятся в аккаунте.';
        startBtn.classList.add('hidden');
        submitScore(won);
    }

    async function submitScore(won) {
        if (!state.attemptId || state.pendingScore === null || state.submitting) return;

        state.submitting = true;
        startBtn.disabled = true;
        gameMessage.textContent = '';
        try {
            const response = await fetch(finishUrl, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-CSRFToken': csrfToken,
                },
                credentials: 'same-origin',
                body: JSON.stringify({
                    attempt_id: state.attemptId,
                    score: state.pendingScore,
                }),
            });
            const result = await response.json();
            if (!response.ok) throw new Error(result.error || 'Не удалось сохранить результат.');

            state.attemptId = null;
            state.pendingScore = null;
            state.pendingWon = false;
            state.dailyPoints = result.today_points;
            pointsEl.textContent = result.today_points;
            document.getElementById('daily-points').textContent = result.today_points;
            balanceEl.textContent = result.bonus_points;
            updateAttempts(result.attempts_remaining);

            overlayTitle.textContent = won ? '🎂 Торт готов!' : 'Игра окончена';
            overlayText.textContent = `Слоёв в торте: ${result.attempt_points}. Начислено ${result.attempt_points} баллов. Сегодня набрано ${result.today_points}.`;
            if (result.attempt_points && result.expires_on) {
                overlayText.textContent += ` Эти баллы действуют до ${new Date(result.expires_on + 'T00:00:00').toLocaleDateString('ru-RU')}.`;
            }

            if (state.attemptsLeft > 0) {
                startBtn.textContent = 'Играть снова';
                startBtn.classList.remove('hidden');
            } else {
                startBtn.classList.add('hidden');
                overlayText.textContent += ' Попытки на сегодня закончились — приходи завтра!';
            }
        } catch (error) {
            overlayTitle.textContent = 'Не удалось сохранить результат';
            overlayText.textContent = `У тебя ${state.pendingScore} баллов. Нажми кнопку ниже, чтобы повторить отправку.`;
            startBtn.textContent = 'Повторить отправку';
            startBtn.classList.remove('hidden');
            gameMessage.textContent = error.message;
        } finally {
            state.submitting = false;
            startBtn.disabled = false;
        }
    }

    function finishManually() {
        if (!state.attemptId || state.cakes.length === 0) return;
        state.playing = false;
        cancelAnimationFrame(state.rafId);
        currentCake.classList.add('hidden');
        endGame(true);
    }

    startBtn.addEventListener('click', function () {
        if (state.pendingScore !== null) {
            submitScore(state.pendingWon);
        } else {
            reserveAttempt();
        }
    });
    gameArea.addEventListener('pointerdown', function (e) {
        if (e.target === finishBtn) return;
        if (state.playing) stopCake();
    });
    finishBtn.addEventListener('click', function (e) {
        e.stopPropagation();
        finishManually();
    });
    document.addEventListener('keydown', function (e) {
        if (e.code === 'Space' && state.playing) {
            e.preventDefault();
            stopCake();
        }
    });

})();
