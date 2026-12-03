document.addEventListener('DOMContentLoaded', function () {
    // Confirm dialogs for destructive or status-changing forms
    document.querySelectorAll('form[data-confirm]').forEach(function (form) {
        form.addEventListener('submit', function (event) {
            const message = form.getAttribute('data-confirm') || 'Are you sure?';
            if (!window.confirm(message)) {
                event.preventDefault();
            }
        });
    });

    // Enforce minimum date of today on booking date inputs
    const bookingDateInput = document.querySelector('input[type="date"][name="booking_date"]');
    if (bookingDateInput && !bookingDateInput.min) {
        const today = new Date();
        const year = today.getFullYear();
        const month = String(today.getMonth() + 1).padStart(2, '0');
        const day = String(today.getDate()).padStart(2, '0');
        bookingDateInput.min = `${year}-${month}-${day}`;
    }

    // Auto-dismiss non-error alerts after 5 seconds
    document.querySelectorAll('.alert.auto-dismiss').forEach(function (alertEl) {
        setTimeout(function () {
            if (window.bootstrap && window.bootstrap.Alert) {
                const bsAlert = window.bootstrap.Alert.getOrCreateInstance(alertEl);
                bsAlert.close();
            }
        }, 5000);
    });

    // Add Show/Hide Password toggle icon to every password input
    function bindPasswordToggle(input, toggleBtn) {
        if (toggleBtn.dataset.bound === 'true') {
            return;
        }
        toggleBtn.dataset.bound = 'true';
        toggleBtn.addEventListener('click', function () {
            const isHidden = input.type === 'password';
            input.type = isHidden ? 'text' : 'password';
            toggleBtn.setAttribute('aria-pressed', isHidden ? 'true' : 'false');
            toggleBtn.setAttribute('aria-label', isHidden ? 'Hide password' : 'Show password');
            toggleBtn.title = isHidden ? 'Hide password' : 'Show password';
            toggleBtn.innerHTML = isHidden
                ? '<i class="bi bi-eye-slash"></i>'
                : '<i class="bi bi-eye"></i>';
        });
    }

    document.querySelectorAll('.password-input-group').forEach(function (group) {
        const input = group.querySelector('input[type="password"], input[type="text"]');
        const toggleBtn = group.querySelector('.password-toggle-btn');
        if (input && toggleBtn) {
            bindPasswordToggle(input, toggleBtn);
        }
    });

    document.querySelectorAll('input[type="password"]').forEach(function (input) {
        if (input.closest('.password-input-group')) {
            return;
        }

        const group = document.createElement('div');
        group.className = 'input-group password-input-group';

        input.parentNode.insertBefore(group, input);
        group.appendChild(input);

        const toggleBtn = document.createElement('button');
        toggleBtn.type = 'button';
        toggleBtn.className = 'btn btn-outline-secondary password-toggle-btn';
        toggleBtn.setAttribute('aria-label', 'Show password');
        toggleBtn.setAttribute('aria-pressed', 'false');
        toggleBtn.title = 'Show password';
        toggleBtn.innerHTML = '<i class="bi bi-eye"></i>';

        bindPasswordToggle(input, toggleBtn);
        group.appendChild(toggleBtn);
    });

    // Fixora AI Assistant Chatbot
    const assistantPanel = document.getElementById('fixora-assistant-panel');
    const openHeroBtn = document.getElementById('open-ai-assistant-btn');
    const fabBtn = document.getElementById('ai-assistant-fab');
    const closeBtn = document.getElementById('close-ai-assistant-btn');
    const chatMessages = document.getElementById('ai-chat-messages');
    const suggestionsBox = document.getElementById('ai-suggestions');
    const chatForm = document.getElementById('ai-assistant-form');
    const chatInput = document.getElementById('ai-assistant-input');

    if (assistantPanel && chatForm && chatInput && chatMessages) {
        const endpoint = assistantPanel.getAttribute('data-endpoint');

        function openAssistant() {
            assistantPanel.classList.remove('d-none');
            assistantPanel.setAttribute('aria-hidden', 'false');
            if (openHeroBtn) {
                openHeroBtn.setAttribute('aria-expanded', 'true');
            }
            chatInput.focus();
        }

        function closeAssistant() {
            assistantPanel.classList.add('d-none');
            assistantPanel.setAttribute('aria-hidden', 'true');
            if (openHeroBtn) {
                openHeroBtn.setAttribute('aria-expanded', 'false');
            }
        }

        function appendMessage(text, sender, links) {
            const wrapper = document.createElement('div');
            wrapper.className = 'ai-msg ' + (sender === 'user' ? 'ai-msg-user' : 'ai-msg-bot');

            const bubble = document.createElement('div');
            bubble.className = 'ai-bubble';
            bubble.textContent = text;
            wrapper.appendChild(bubble);

            if (Array.isArray(links) && links.length > 0) {
                const linksRow = document.createElement('div');
                linksRow.className = 'ai-msg-links';
                links.forEach(function (item) {
                    if (item && item.url && item.label) {
                        const a = document.createElement('a');
                        a.href = item.url;
                        a.className = 'btn btn-outline-primary btn-sm py-0 px-2';
                        a.textContent = item.label;
                        linksRow.appendChild(a);
                    }
                });
                wrapper.appendChild(linksRow);
            }

            chatMessages.appendChild(wrapper);
            chatMessages.scrollTop = chatMessages.scrollHeight;
            return wrapper;
        }

        function renderSuggestions(suggestions) {
            if (!suggestionsBox || !Array.isArray(suggestions) || suggestions.length === 0) {
                return;
            }
            suggestionsBox.innerHTML = '';
            suggestions.slice(0, 4).forEach(function (text) {
                const chip = document.createElement('button');
                chip.type = 'button';
                chip.className = 'ai-chip';
                chip.setAttribute('data-question', text);
                chip.textContent = text;
                suggestionsBox.appendChild(chip);
            });
        }

        async function askAssistant(questionText) {
            const question = (questionText || '').trim();
            if (!question) {
                return;
            }
            appendMessage(question, 'user', []);
            chatInput.value = '';
            const loadingNode = appendMessage('Thinking...', 'bot', []);

            const csrfInput = chatForm.querySelector('input[name="csrfmiddlewaretoken"]');
            const csrfToken = csrfInput ? csrfInput.value : '';

            try {
                const response = await fetch(endpoint, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-CSRFToken': csrfToken,
                    },
                    body: JSON.stringify({ question: question }),
                });
                const data = await response.json();
                loadingNode.remove();

                if (!response.ok) {
                    appendMessage(data.error || 'Unable to answer right now. Please try again.', 'bot', []);
                    return;
                }
                appendMessage(data.reply || 'Here is what I found.', 'bot', data.links || []);
                renderSuggestions(data.suggestions);
            } catch (err) {
                loadingNode.remove();
                appendMessage('Connection error while contacting Fixora AI Guide. Please try again.', 'bot', []);
            }
        }

        if (openHeroBtn) {
            openHeroBtn.addEventListener('click', openAssistant);
        }
        if (fabBtn) {
            fabBtn.addEventListener('click', function () {
                if (assistantPanel.classList.contains('d-none')) {
                    openAssistant();
                } else {
                    closeAssistant();
                }
            });
        }
        if (closeBtn) {
            closeBtn.addEventListener('click', closeAssistant);
        }
        if (suggestionsBox) {
            suggestionsBox.addEventListener('click', function (event) {
                const chip = event.target.closest('.ai-chip');
                if (chip) {
                    askAssistant(chip.getAttribute('data-question') || chip.textContent);
                }
            });
        }
        chatForm.addEventListener('submit', function (event) {
            event.preventDefault();
            askAssistant(chatInput.value);
        });
    }
});
