document.addEventListener('DOMContentLoaded', () => {
    // ── DOM refs ──
    const dropZone = document.getElementById('drop-zone');
    const fileInput = document.getElementById('file-input');
    const previewContainer = document.getElementById('preview-container');
    const imagePreview = document.getElementById('image-preview');
    const pdfPreview = document.getElementById('pdf-preview');
    window.currentPdfUrl = null;
    window.goToPdfPage = function(pageNum) {
        if (pdfPreview && window.currentPdfUrl) {
            pdfPreview.src = window.currentPdfUrl + '#page=' + pageNum;
            previewContainer.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
    };
    const removeBtn = document.getElementById('remove-btn');
    const extractBtn = document.getElementById('extract-btn');
    const resultsSection = document.getElementById('results-section');
    const resultsContent = document.getElementById('results-content');
    const loading = document.getElementById('loading');
    const copyBtn = document.getElementById('copy-btn');
    const copyToNotesBtn = document.getElementById('copy-to-notes-btn');
    const langSelect = document.getElementById('lang-select');
    const templateSelect = document.getElementById('template-select');
    const historyToggle = document.getElementById('history-toggle');
    const historyPanel = document.getElementById('history-panel');
    const historyList = document.getElementById('history-list');
    const clearHistoryBtn = document.getElementById('clear-history');
    const exportBtn = document.getElementById('export-btn');
    const exportMenu = document.querySelector('.export-menu');
    const openTranslateBtn = document.getElementById('open-translate-btn');
    const translateBtn = document.getElementById('translate-btn');
    const targetLangSelect = document.getElementById('target-lang-select');
    const slidebarOverlay = document.getElementById('slidebar-overlay');
    const translateSlidebar = document.getElementById('translate-slidebar');
    const closeSlidebarBtn = document.getElementById('close-slidebar-btn');
    const translationContent = document.getElementById('translation-content');
    const autoDetectToggle = document.getElementById('auto-detect-toggle');
    const cropBtn = document.getElementById('crop-btn');
    const batchContainer = document.getElementById('batch-container');
    const batchList = document.getElementById('batch-list');
    const clearBatchBtn = document.getElementById('clear-batch-btn');

    // Chat Panel refs
    const aiChatPanel = document.getElementById('ai-chat-panel');
    const chatContainer = document.getElementById('chat-container');
    const minimizeChatBtn = document.getElementById('minimize-chat-btn');
    const maximizeChatBtn = document.getElementById('maximize-chat-btn');
    const resetChatBtn = document.getElementById('reset-chat-btn');
    const chatTabBtn = document.querySelector('[data-tab="chat"]');
    const questionsTabBtn = document.querySelector('[data-tab="questions"]');
    const chatTab = document.getElementById('chat-tab');
    const questionsTab = document.getElementById('questions-tab');
    const questionsList = document.getElementById('questions-list');
    const generateMoreBtn = document.getElementById('generate-more-btn');

    let currentFile = null;
    let saveTimer = null;
    let scanHistory = JSON.parse(localStorage.getItem('ocrHistory') || '[]');
    let cropper = null;
    let batchQueue = [];
    let isBatchMode = false;
    let generatedQuestions = []; // Keep track of questions to avoid duplicates

    // ── Init ──
    renderHistory();

    // ── Tab Switching ──
    function switchPanelTab(tab) {
        if (tab === 'chat') {
            chatTabBtn.classList.add('active');
            questionsTabBtn.classList.remove('active');
            chatTab.classList.add('active');
            questionsTab.classList.remove('active');
        } else {
            questionsTabBtn.classList.add('active');
            chatTabBtn.classList.remove('active');
            questionsTab.classList.add('active');
            chatTab.classList.remove('active');
        }
    }

    chatTabBtn?.addEventListener('click', () => switchPanelTab('chat'));
    questionsTabBtn?.addEventListener('click', () => switchPanelTab('questions'));

    // ── Drop zone ──
    dropZone.addEventListener('click', () => fileInput.click());

    dropZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        dropZone.classList.add('dragover');
    });

    ['dragleave', 'drop'].forEach(ev =>
        dropZone.addEventListener(ev, () => dropZone.classList.remove('dragover'))
    );

    dropZone.addEventListener('drop', (e) => {
        e.preventDefault();
        if (e.dataTransfer.files.length) handleFile(e.dataTransfer.files[0]);
    });

    fileInput.addEventListener('change', (e) => {
        if (e.target.files.length) handleFile(e.target.files);
    });

    if (clearBatchBtn) {
        clearBatchBtn.addEventListener('click', () => {
            batchQueue = [];
            isBatchMode = false;
            batchContainer.classList.add('hidden');
            dropZone.classList.remove('hidden');
            extractBtn.disabled = true;
        });
    }

    removeBtn.addEventListener('click', resetUI);
    extractBtn.addEventListener('click', () => isBatchMode ? startBatch() : performOCR());
    if (translateBtn) translateBtn.addEventListener('click', performTranslation);
    if (cropBtn) cropBtn.addEventListener('click', toggleCropper);

    // ── Slidebar Handlers ──
    if (openTranslateBtn) {
        openTranslateBtn.addEventListener('click', () => {
            translateSlidebar.classList.remove('closed');
            slidebarOverlay.classList.remove('hidden');
        });
    }

    function closeSlidebar() {
        if(translateSlidebar) translateSlidebar.classList.add('closed');
        if(slidebarOverlay) slidebarOverlay.classList.add('hidden');
    }

    if (closeSlidebarBtn) closeSlidebarBtn.addEventListener('click', closeSlidebar);
    if (slidebarOverlay) slidebarOverlay.addEventListener('click', closeSlidebar);

    // ── History ──
    historyToggle.addEventListener('click', () => historyPanel.classList.toggle('hidden'));

    clearHistoryBtn.addEventListener('click', () => {
        scanHistory = [];
        saveHistory();
        renderHistory();
    });

    // ── Export ──
    if (exportBtn) {
        exportBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            exportMenu.classList.toggle('hidden');
        });
    }

    document.addEventListener('click', () => {
        if (exportMenu) exportMenu.classList.add('hidden');
    });

    if (exportMenu) {
        exportMenu.querySelectorAll('button').forEach(btn =>
            btn.addEventListener('click', () => exportResults(btn.dataset.type))
        );
    }

    copyBtn.addEventListener('click', copyToClipboard);

    // ── Maximize / Minimize Chat ──
    if (minimizeChatBtn) {
        minimizeChatBtn.addEventListener('click', () => {
            aiChatPanel.classList.toggle('minimized');
            minimizeChatBtn.textContent = aiChatPanel.classList.contains('minimized') ? '➕' : '➖';
        });
    }

    if (maximizeChatBtn) {
        maximizeChatBtn.addEventListener('click', () => {
            aiChatPanel.classList.toggle('maximized');
            maximizeChatBtn.textContent = aiChatPanel.classList.contains('maximized') ? '❐' : '🔲';
            document.body.style.overflow = aiChatPanel.classList.contains('maximized') ? 'hidden' : '';
        });
    }

    // ── File handling ──
    function handleFile(fileOrFileList) {
        if (fileOrFileList instanceof FileList) {
            if (fileOrFileList.length > 1) {
                setupBatch(fileOrFileList);
                return;
            }
            fileOrFileList = fileOrFileList[0];
        }

        const file = fileOrFileList;
        const isImage = file.type.startsWith('image/');
        const isPDF = file.type === 'application/pdf' || file.name.toLowerCase().endsWith('.pdf');

        if (!isImage && !isPDF) {
            alert('Please upload an image or a PDF file.');
            return;
        }

        currentFile = file;
        isBatchMode = false;
        batchContainer.classList.add('hidden');

        if (isImage) {
            if (pdfPreview) pdfPreview.style.display = 'none';
            imagePreview.style.display = 'block';
            const reader = new FileReader();
            reader.onload = (e) => {
                imagePreview.src = e.target.result;
                showPreview();
                if (cropper) {
                    cropper.destroy();
                    cropper = null;
                }
            };
            reader.readAsDataURL(file);
        } else if (isPDF) {
            imagePreview.style.display = 'none';
            if (pdfPreview) {
                pdfPreview.style.display = 'block';
                window.currentPdfUrl = URL.createObjectURL(file);
                pdfPreview.src = window.currentPdfUrl;
            }
            showPreview();
        } else {
            imagePreview.src = 'https://cdn-icons-png.flaticon.com/512/337/337946.png';
            showPreview();
        }
    }

    function setupBatch(files) {
        batchQueue = Array.from(files);
        isBatchMode = true;
        batchContainer.classList.remove('hidden');
        previewContainer.classList.add('hidden');
        dropZone.classList.add('hidden');
        extractBtn.disabled = false;
        renderBatchList();
    }

    function renderBatchList() {
        batchList.innerHTML = batchQueue.map((f, i) => `
            <div class="batch-item" id="batch-item-${i}">
                <span>${f.name}</span>
                <span class="batch-status">Pending</span>
            </div>
        `).join('');
    }

    function toggleCropper() {
        if (cropper) {
            cropper.destroy();
            cropper = null;
            cropBtn.textContent = '✂ Crop Image';
        } else {
            cropper = new Cropper(imagePreview, {
                viewMode: 1,
                movable: false,
                zoomable: false,
                rotatable: false,
                scalable: false
            });
            cropBtn.textContent = '✅ Apply Crop';
        }
    }

    function showPreview() {
        previewContainer.classList.remove('hidden');
        dropZone.classList.add('hidden');
        extractBtn.disabled = false;
    }

    function resetUI() {
        currentFile = null;
        fileInput.value = '';
        if (pdfPreview) {
            pdfPreview.src = '';
            pdfPreview.style.display = 'none';
        }
        imagePreview.style.display = 'block';
        previewContainer.classList.add('hidden');
        dropZone.classList.remove('hidden');
        extractBtn.disabled = true;
        resultsSection.classList.add('hidden');
        resultsContent.value = '';
        if (translationContent) translationContent.value = '';
        closeSlidebar();
        batchContainer.classList.add('hidden');
        if (cropper) {
            cropper.destroy();
            cropper = null;
        }
        if (questionsList) {
            generatedQuestions = [];
            questionsList.innerHTML = `
                <div class="questions-empty">
                    <div class="pulse-icon">📂</div>
                    <p>Upload a document to generate questions automatically.</p>
                </div>
            `;
        }
        if (generateMoreBtn) generateMoreBtn.disabled = true;
    }

    // ── OCR ──
    async function startBatch() {
        extractBtn.disabled = true;
        for (let i = 0; i < batchQueue.length; i++) {
            const item = document.getElementById(`batch-item-${i}`);
            item.classList.add('processing');
            item.querySelector('.batch-status').textContent = 'Processing...';
            
            currentFile = batchQueue[i];
            await performOCR(true);
            
            item.classList.remove('processing');
            item.classList.add('done');
            item.querySelector('.batch-status').textContent = 'Done';
        }
        extractBtn.disabled = false;
        alert('Batch processing complete!');
    }

    async function performOCR(isBatch = false) {
        if (!currentFile) return;

        if (!isBatch) {
            resultsSection.classList.remove('hidden');
            resultsContent.value = '';
            if (translationContent) translationContent.value = '';
            loading.classList.remove('hidden');
            extractBtn.disabled = true;
            removeBtn.classList.add('hidden');
            resultsSection.scrollIntoView({ behavior: 'smooth' });
        }

        const formData = new FormData();
        
        // Handle cropping — must always send blob with an explicit filename + MIME type
        if (cropper && !isBatch) {
            const mimeType = currentFile.type || 'image/png';
            const ext = mimeType.split('/')[1]?.replace('jpeg', 'jpg') || 'png';
            const safeName = currentFile.name || `cropped.${ext}`;
            const canvas = cropper.getCroppedCanvas();
            const blob = await new Promise(resolve => canvas.toBlob(resolve, mimeType));
            if (blob) {
                formData.append('file', blob, safeName);
            } else {
                // Fallback: send original file if blob creation failed
                formData.append('file', currentFile, currentFile.name || `upload.${ext}`);
            }
        } else {
            // Ensure we always send a filename (some browsers omit it for certain file types)
            const fname = currentFile.name || 'upload.png';
            formData.append('file', currentFile, fname);
        }

        formData.append('lang', langSelect.value);
        formData.append('auto_classify', autoDetectToggle ? autoDetectToggle.checked : false);

        try {
            const response = await fetch('/predict', { method: 'POST', body: formData });
            const data = await response.json();

            if (data.success) {
                if (isBatch) {
                    // Append results in batch mode
                    const separator = resultsContent.value ? '\n\n--- ' + currentFile.name + ' ---\n\n' : '--- ' + currentFile.name + ' ---\n';
                    renderResults(data.results, true, separator);
                } else {
                    renderResults(data.results);
                }

                // AI Auto-Classification update
                if (data.detected_type) {
                    templateSelect.value = data.detected_type;
                    const tip = document.createElement('div');
                    tip.className = 'vision-tip';
                    tip.style.marginBottom = '1rem';
                    tip.innerHTML = `<span>✨</span> Classifying as: <strong>${data.detected_type}</strong>`;
                    resultsContent.parentElement.insertBefore(tip, resultsContent);
                    setTimeout(() => tip.remove(), 7000);
                }

                addToHistory(data.results, data.raw_text);
                generateQuestionBank(data.raw_text);
            } else {
                resultsContent.innerHTML = `<div class="error-msg">Error: ${data.error}</div>`;
            }
        } catch {
            resultsContent.innerHTML = `<div class="error-msg">Network error occurred.</div>`;
        } finally {
            loading.classList.add('hidden');
            extractBtn.disabled = false;
            removeBtn.classList.remove('hidden');
        }
    }

    async function performTranslation() {
        const texts = resultsContent.value;
        if (!texts) {
            alert("No text to translate.");
            return;
        }

        translateBtn.disabled = true;
        const originalText = translateBtn.textContent;
        translateBtn.textContent = 'Translating...';

        try {
            const response = await fetch('/translate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ text: texts, target_lang: targetLangSelect.value })
            });
            const data = await response.json();
            if (data.success) {
                if (translationContent) translationContent.value = data.translated_text;
            } else {
                alert('Translation error: ' + data.error);
            }
        } catch (e) {
            alert('Network error during translation.');
        } finally {
            translateBtn.disabled = false;
            translateBtn.textContent = originalText;
        }
    }

    function renderResults(results, append = false, appendPrefix = '') {
        if (results.length === 0 && !append) {
            resultsContent.value = 'No text detected in this image.';
            return;
        }

        const combinedText = results.map(res => res.text).join('\n');

        if (!append) {
            resultsContent.value = combinedText;
        } else {
            resultsContent.value += appendPrefix + combinedText;
        }
    }

    function escapeHTML(str) {
        return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    }

    // ── History ──
    function addToHistory(results, rawText) {
        if (!results.length) return;
        scanHistory.unshift({
            id: Date.now(),
            date: new Date().toLocaleString(),
            snippet: results[0].text,
            results,
            rawText
        });
        if (scanHistory.length > 10) scanHistory.pop();
        saveHistory();
        renderHistory();
    }

    function renderHistory() {
        if (scanHistory.length === 0) {
            historyList.innerHTML = '<p class="text-muted small">No previous scans found.</p>';
            return;
        }

        const frag = document.createDocumentFragment();
        scanHistory.forEach(item => {
            const div = document.createElement('div');
            div.className = 'history-item';
            div.dataset.id = item.id;
            div.innerHTML = `
                <div class="history-item-info">
                    <span class="history-item-text">${escapeHTML(item.snippet)}</span>
                    <span class="history-item-date">${item.date}</span>
                </div>
                <span class="accent">➜</span>
            `;
            div.addEventListener('click', () => {
                resultsSection.classList.remove('hidden');
                renderResults(item.results);
                historyPanel.classList.add('hidden');
                resultsSection.scrollIntoView({ behavior: 'smooth', block: 'start' });
            });
            frag.appendChild(div);
        });

        historyList.innerHTML = '';
        historyList.appendChild(frag);
    }

    function saveHistory() {
        localStorage.setItem('ocrHistory', JSON.stringify(scanHistory));
    }

    // ── Export ──
    async function exportResults(format) {
        const textVal = resultsContent.value;
        const texts = textVal ? [textVal] : [];
        let content, mimeType = 'text/plain', extension = 'txt';

        if (format === 'json') {
            content = JSON.stringify({ timestamp: new Date().toISOString(), language: langSelect.value, results: texts }, null, 2);
            mimeType = 'application/json';
            extension = 'json';
        } else if (format === 'pdf') {
            try {
                const res = await fetch('/export_pdf', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ results: texts })
                });
                const blob = await res.blob();
                const url = URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = `ocr_export_${Date.now()}.pdf`;
                a.click();
                URL.revokeObjectURL(url);
                return;
            } catch (e) {
                alert('Error generating PDF');
                return;
            }
        } else if (format === 'md') {
            content = `# OCR Extraction - ${new Date().toLocaleDateString()}\n\n## Extracted Text\n\n${texts.join('\n')}`;
            extension = 'md';
        } else if (format === 'csv') {
            // Call refill with table template to get CSV if not already done
            const rawText = texts.join('\n');
            try {
                const res = await fetch('/refine', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ text: rawText, template: 'table' })
                });
                const data = await res.json();
                content = data.refined_text;
                extension = 'csv';
                mimeType = 'text/csv';
            } catch (e) {
                alert('Error generating CSV');
                return;
            }
        } else if (format === 'handwritten') {
            try {
                const res = await fetch('/export_handwritten', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ results: texts })
                });
                const blob = await res.blob();
                if (!blob || blob.size === 0) throw new Error("Empty PDF");
                const url = URL.createObjectURL(blob);
                const a = document.createElement('a');
                a.href = url;
                a.download = `handwritten_export_${Date.now()}.pdf`;
                a.click();
                URL.revokeObjectURL(url);
                return;
            } catch (e) {
                alert('Error generating Handwritten PDF');
                return;
            }
        } else {
            content = texts.join('\n');
        }

        const blob = new Blob([content], { type: mimeType });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `ocr_export_${Date.now()}.${extension}`;
        a.click();
        URL.revokeObjectURL(url);
    }

    function copyToClipboard() {
        const texts = resultsContent.value;
        navigator.clipboard.writeText(texts || '').then(() => {
            copyBtn.textContent = 'Copied!';
            setTimeout(() => copyBtn.textContent = 'Copy', 2000);
        });
    }

    // ── AI Chat ──
    const chatMessages = document.getElementById('chat-messages');
    const chatInput = document.getElementById('chat-input');
    const sendChatBtn = document.getElementById('send-chat-btn');
    const chatModelSelect = document.getElementById('chat-model-select');

    function addMessage(text, sender) {
        const msgDiv = document.createElement('div');
        msgDiv.className = `message ${sender}`;
        
        let html = escapeHTML(text)
            .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
            .replace(/`(.*?)`/g, '<code>$1</code>')
            .replace(/\[Page\s+(\d+)\]/gi, '<button style="background:none; border:none; color:#0eA5E9; text-decoration:underline; font-weight:bold; cursor:pointer;" onclick="window.goToPdfPage($1)">[Page $1]</button>')
            .replace(/\n/g, '<br>');
            
        msgDiv.innerHTML = html;
        chatMessages.appendChild(msgDiv);
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    async function generateQuestionBank(text, isMore = false) {
        if (!text || text.length < 50) return;
        if (!questionsList) return; // Guard: element might not exist yet

        if (!isMore) {
            questionsList.innerHTML = '<div class="loading-questions"><div class="spinner small"></div><p>Generating questions...</p></div>';
            generatedQuestions = [];
        } else {
            if (generateMoreBtn) {
                generateMoreBtn.disabled = true;
                generateMoreBtn.textContent = 'Generating...';
            }
        }

        try {
            const response = await fetch('/generate_questions', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ 
                    text: text, 
                    exclude: generatedQuestions
                })
            });
            const data = await response.json();
            
            if (data.success && data.questions) {
                if (!isMore) questionsList.innerHTML = '';
                
                data.questions.forEach(q => {
                    if (!generatedQuestions.includes(q)) {
                        generatedQuestions.push(q);
                        const div = document.createElement('div');
                        div.className = 'question-item';
                        div.textContent = q;
                        div.onclick = () => {
                            switchPanelTab('chat');
                            chatInput.value = q;
                            sendChatMessage();
                        };
                        questionsList.appendChild(div);
                    }
                });
                if (generateMoreBtn) generateMoreBtn.disabled = false;
            } else {
                if (!isMore) questionsList.innerHTML = '<p class="small text-muted">Could not generate questions.</p>';
            }
        } catch (e) {
            if (!isMore) questionsList.innerHTML = '<p class="small text-muted">Error connecting to AI service.</p>';
        } finally {
            if (generateMoreBtn) generateMoreBtn.textContent = 'Generate More Questions';
        }
    }

    if (generateMoreBtn) {
        generateMoreBtn.addEventListener('click', () => {
            const text = resultsContent.value;
            if (text) generateQuestionBank(text, true);
        });
    }

    function showTypingIndicator() {
        const indicator = document.createElement('div');
        indicator.className = 'typing-indicator';
        indicator.id = 'typing-indicator';
        indicator.innerHTML = '<span class="dot"></span><span class="dot"></span><span class="dot"></span>';
        chatMessages.appendChild(indicator);
        chatMessages.scrollTop = chatMessages.scrollHeight;
    }

    function removeTypingIndicator() {
        const indicator = document.getElementById('typing-indicator');
        if (indicator) indicator.remove();
    }

    async function sendChatMessage() {
        const question = chatInput.value.trim();
        const model = chatModelSelect ? chatModelSelect.value : 'gemini-2.0-flash';
        
        if (!question) return;

        addMessage(question, 'human');
        chatInput.value = '';
        chatInput.style.height = 'auto';

        showTypingIndicator();
        sendChatBtn.disabled = true;

        try {
            const response = await fetch('/chat', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ question: question, model: model })
            });
            
            removeTypingIndicator();
            
            if (!response.ok) {
                let errorMsg = 'Server error';
                try {
                    const data = await response.json();
                    errorMsg = data.error || errorMsg;
                } catch(e) {}
                addMessage(`Error: ${errorMsg}`, 'ai');
                return;
            }

            const msgDiv = document.createElement('div');
            msgDiv.className = 'message ai';
            chatMessages.appendChild(msgDiv);
            chatMessages.scrollTop = chatMessages.scrollHeight;

            const reader = response.body.getReader();
            const decoder = new TextDecoder('utf-8');
            let fullText = '';
            // To handle chunks that get split in the middle of a line
            let buffer = '';

            while (true) {
                const { done, value } = await reader.read();
                if (done) break;

                buffer += decoder.decode(value, { stream: true });
                const lines = buffer.split('\n');
                
                // Keep the last part in buffer because it might be incomplete
                buffer = lines.pop();

                for (const line of lines) {
                    if (line.startsWith('data: ')) {
                        const dataStr = line.substring(6).trim();
                        if (!dataStr) continue;
                        
                        try {
                            const data = JSON.parse(dataStr);
                            if (data.error) {
                                fullText += `\n**Error:** ${data.error}`;
                            } else if (data.chunk) {
                                fullText += data.chunk;
                            }
                            
                            let html = escapeHTML(fullText)
                                .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
                                .replace(/`(.*?)`/g, '<code>$1</code>')
                                .replace(/\[Page\s+(\d+)\]/gi, '<button style="background:none; border:none; color:#0eA5E9; text-decoration:underline; font-weight:bold; cursor:pointer;" onclick="window.goToPdfPage($1)">[Page $1]</button>')
                                .replace(/\n/g, '<br>');
                                
                            msgDiv.innerHTML = html;
                            chatMessages.scrollTop = chatMessages.scrollHeight;
                        } catch (err) {
                            console.error('Error parsing streaming chunk:', err, dataStr);
                        }
                    }
                }
            }
        } catch (err) {
            removeTypingIndicator();
            addMessage('Network error. Please try again.', 'ai');
        } finally {
            sendChatBtn.disabled = false;
        }
    }

    chatInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendChatMessage();
        }
    });

    chatInput.addEventListener('input', () => {
        chatInput.style.height = 'auto';
        chatInput.style.height = chatInput.scrollHeight + 'px';
    });

    sendChatBtn.addEventListener('click', sendChatMessage);

    resetChatBtn.addEventListener('click', async () => {
        if (!confirm('Reset current chat and indexed document?')) return;

        try {
            await fetch('/reset_chat', { method: 'POST' });
            chatMessages.innerHTML = `
                <div class="chat-welcome">
                    <div class="welcome-icon">
                        <span style="font-size:60px; display:block; line-height:1;">🤖</span>
                    </div>
                    <h3>AI Chat Assistant</h3>
                    <p>Ask anything! If you upload a PDF, I'll answer based on its content.</p>
                </div>
            `;
            // Keep input enabled for general chat
            chatInput.disabled = false;
            sendChatBtn.disabled = false;
            alert('Chat reset and vector store cleared.');
        } catch (err) {
            alert('Error resetting chat.');
        }
    });

    // Chat is always enabled now due to general chat support
    chatInput.disabled = false;
    sendChatBtn.disabled = false;

    // ── Top Navigation Logic ──
    const topNavBtns = document.querySelectorAll('.nav-btn');
    const sections = document.querySelectorAll('.content-section');

    topNavBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            const sectionId = btn.getAttribute('data-section');
            if (!sectionId) return;

            // Update active state for buttons
            topNavBtns.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');

            // Show target section, hide others
            sections.forEach(sec => {
                if (sec.id === sectionId) {
                    sec.classList.remove('hidden');
                } else {
                    sec.classList.add('hidden');
                }
            });
        });
    });

    // ── Standalone Translate Logic ──
    const standaloneTranslateBtn = document.getElementById('standalone-translate-btn');
    const standaloneTranslateInput = document.getElementById('standalone-translate-input');
    const standaloneTargetLang = document.getElementById('standalone-target-lang-select');
    const standaloneTranslateResult = document.getElementById('standalone-translation-content');

    if (standaloneTranslateBtn) {
        standaloneTranslateBtn.addEventListener('click', async () => {
            const text = standaloneTranslateInput.value.trim();
            const targetLang = standaloneTargetLang.value;

            if (!text) {
                alert('Please enter text to translate.');
                return;
            }

            standaloneTranslateBtn.disabled = true;
            standaloneTranslateBtn.textContent = 'Translating...';
            standaloneTranslateResult.value = '';

            try {
                const response = await fetch('/translate', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ text: text, target_lang: targetLang })
                });

                const data = await response.json();
                if (data.success) {
                    standaloneTranslateResult.value = data.translated_text;
                } else {
                    alert('Translation failed: ' + data.error);
                }
            } catch (error) {
                alert('Network error during translation.');
            } finally {
                standaloneTranslateBtn.disabled = false;
                standaloneTranslateBtn.textContent = 'Translate Now';
            }
        });
    }

    // ── AI Writer Logic ──
    const aiWriterBtn = document.getElementById('ai-writer-btn');
    const aiWriterPrompt = document.getElementById('ai-writer-prompt');
    const aiWriterResult = document.getElementById('ai-writer-result');

    if (aiWriterBtn) {
        aiWriterBtn.addEventListener('click', async () => {
            const promptText = aiWriterPrompt.value.trim();
            if (!promptText) {
                alert('Please enter a description for the AI Writer.');
                return;
            }

            aiWriterBtn.disabled = true;
            aiWriterBtn.textContent = 'Generating...';
            aiWriterResult.value = '';

            try {
                const response = await fetch('/ai_writer', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ prompt: promptText })
                });
                const data = await response.json();
                if (data.success) {
                    aiWriterResult.value = data.generated_text;
                } else {
                    alert('AI Writer error: ' + data.error);
                }
            } catch (e) {
                alert('Network error.');
            } finally {
                aiWriterBtn.disabled = false;
                aiWriterBtn.textContent = 'Generate Content';
            }
        });
    }

    // ── AI Detector Logic ──
    const aiDetectorBtn = document.getElementById('ai-detector-btn');
    const aiDetectorInput = document.getElementById('ai-detector-input');
    const aiDetectorResultBox = document.getElementById('ai-detector-result');
    const aiScoreValue = document.getElementById('ai-score-value');
    const aiVerdictTitle = document.getElementById('ai-verdict-title');
    const aiVerdictDesc = document.getElementById('ai-verdict-desc');
    const scoreCircle = document.querySelector('.detector-score-circle');

    const aiDetectorFile = document.getElementById('ai-detector-file');
    const aiDetectorFileName = document.getElementById('ai-detector-file-name');

    if (aiDetectorFile) {
        aiDetectorFile.addEventListener('change', async (e) => {
            const file = e.target.files[0];
            if (!file) return;

            aiDetectorFileName.textContent = `Uploading ${file.name}...`;
            aiDetectorInput.value = 'Extracting text...';
            
            const formData = new FormData();
            formData.append('file', file);

            try {
                const response = await fetch('/extract_text', {
                    method: 'POST',
                    body: formData
                });
                const data = await response.json();
                
                if (data.success) {
                    aiDetectorInput.value = data.text;
                    aiDetectorFileName.textContent = `${file.name} loaded.`;
                } else {
                    aiDetectorInput.value = '';
                    aiDetectorFileName.textContent = '';
                    alert('Extraction failed: ' + data.error);
                }
            } catch (err) {
                aiDetectorInput.value = '';
                aiDetectorFileName.textContent = '';
                alert('Network error during file extraction.');
            }
            
            // Clear input so same file can be selected again
            e.target.value = '';
        });
    }

    if (aiDetectorBtn) {
        aiDetectorBtn.addEventListener('click', async () => {
            const textToAnalyze = aiDetectorInput.value.trim();
            if (!textToAnalyze) {
                alert('Please enter some text to analyze.');
                return;
            }

            aiDetectorBtn.disabled = true;
            aiDetectorBtn.textContent = 'Analyzing...';
            aiDetectorResultBox.classList.remove('hidden');
            aiScoreValue.textContent = '...';
            aiVerdictTitle.textContent = 'Analyzing...';
            aiVerdictDesc.textContent = 'Evaluating text patterns, perplexity, and burstiness.';
            scoreCircle.style.background = `conic-gradient(var(--primary) 0%, rgba(255,255,255,0.1) 0%)`;

            try {
                const response = await fetch('/detect_ai', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ text: textToAnalyze })
                });
                const data = await response.json();

                if (data.success) {
                    const score = parseInt(data.ai_percentage);
                    aiScoreValue.textContent = `${score}%`;
                    
                    // Animate circle
                    let color = 'var(--success)'; // Green for human
                    if (score > 40 && score < 70) color = '#f59e0b'; // Yellow for mixed/unsure
                    if (score >= 70) color = '#ef4444'; // Red for AI

                    scoreCircle.style.background = `conic-gradient(${color} ${score}%, rgba(255,255,255,0.1) ${score}%)`;

                    if (score >= 80) {
                        aiVerdictTitle.textContent = 'Likely AI-Generated';
                        aiVerdictDesc.textContent = 'This text exhibits strong patterns commonly associated with AI models.';
                    } else if (score >= 50) {
                        aiVerdictTitle.textContent = 'Mixed or Unsure';
                        aiVerdictDesc.textContent = 'This text has a mix of human and AI characteristics. It may have been heavily edited.';
                    } else {
                        aiVerdictTitle.textContent = 'Likely Human-Written';
                        aiVerdictDesc.textContent = 'This text appears to be written by a human.';
                    }
                } else {
                    aiVerdictTitle.textContent = 'Error';
                    aiVerdictDesc.textContent = data.error || 'Failed to analyze text.';
                }
            } catch (e) {
                aiVerdictTitle.textContent = 'Network Error';
                aiVerdictDesc.textContent = 'Could not connect to the detection service.';
            } finally {
                aiDetectorBtn.disabled = false;
                aiDetectorBtn.textContent = 'Detect AI Content';
            }
        });
    }

    // ── Resizable Chat Panel ──
    const resizeHandle   = document.getElementById('resize-handle');
    const bottomHandle   = document.getElementById('chat-bottom-handle');
    const rightPanel     = document.getElementById('ai-chat-panel');
    const appLayoutEl    = document.getElementById('app-layout');

    // ── Horizontal resize (width) ──
    if (resizeHandle && rightPanel) {
        let isResizingH = false, startX = 0, startWidth = 0;

        resizeHandle.addEventListener('mousedown', (e) => {
            isResizingH = true;
            startX      = e.clientX;
            startWidth  = rightPanel.offsetWidth;
            rightPanel.classList.add('is-resizing');
            resizeHandle.classList.add('dragging');
            document.body.style.cursor     = 'col-resize';
            document.body.style.userSelect = 'none';
            e.preventDefault();
        });

        document.addEventListener('mousemove', (e) => {
            if (!isResizingH) return;
            const dx       = startX - e.clientX;          // drag left = wider
            const newWidth = Math.max(280, Math.min(1000, startWidth + dx));
            rightPanel.style.width = newWidth + 'px';
            rightPanel.style.flex  = 'none';
        });

        document.addEventListener('mouseup', () => {
            if (!isResizingH) return;
            isResizingH = false;
            rightPanel.classList.remove('is-resizing');
            resizeHandle.classList.remove('dragging');
            document.body.style.cursor     = '';
            document.body.style.userSelect = '';
        });
    }

    // ── Vertical resize (height) ──
    if (bottomHandle && rightPanel) {
        let isResizingV = false, startY = 0, startHeight = 0;

        bottomHandle.addEventListener('mousedown', (e) => {
            isResizingV  = true;
            startY       = e.clientY;
            startHeight  = rightPanel.offsetHeight;
            rightPanel.classList.add('is-resizing');
            bottomHandle.classList.add('dragging');
            document.body.style.cursor     = 'row-resize';
            document.body.style.userSelect = 'none';
            e.preventDefault();
        });

        document.addEventListener('mousemove', (e) => {
            if (!isResizingV) return;
            const dy        = e.clientY - startY;
            const newHeight = Math.max(300, Math.min(window.innerHeight - 60, startHeight + dy));
            rightPanel.style.height     = newHeight + 'px';
            rightPanel.style.minHeight  = newHeight + 'px';
        });

        document.addEventListener('mouseup', () => {
            if (!isResizingV) return;
            isResizingV = false;
            rightPanel.classList.remove('is-resizing');
            bottomHandle.classList.remove('dragging');
            document.body.style.cursor     = '';
            document.body.style.userSelect = '';
        });
    }

});
