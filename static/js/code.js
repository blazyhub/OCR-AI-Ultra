document.addEventListener('DOMContentLoaded', () => {
    // ── Setup Left Ace Editor ──
    const editorSource = ace.edit("editor");
    editorSource.setTheme("ace/theme/tomorrow_night_eighties");
    editorSource.session.setMode("ace/mode/python");
    editorSource.setOptions({
        fontSize: "14px",
        showPrintMargin: false,
        enableBasicAutocompletion: true,
        enableLiveAutocompletion: true,
        fontFamily: "'Fira Code', monospace"
    });

    // ── Setup Right Ace Editor ──
    const editorTarget = ace.edit("editor-target");
    editorTarget.setTheme("ace/theme/tomorrow_night_eighties");
    editorTarget.session.setMode("ace/mode/javascript");
    editorTarget.setOptions({
        fontSize: "14px",
        showPrintMargin: false,
        readOnly: true,
        fontFamily: "'Fira Code', monospace"
    });

    const sourceLangSelect = document.getElementById('language-select');
    const targetLangSelect = document.getElementById('target-language-select');
    const translateBtn = document.getElementById('translate-btn');

    // Map UI language to Ace Editor Mode
    const aceModes = {
        'python': 'python',
        'javascript': 'javascript',
        'java': 'java',
        'cpp': 'c_cpp',
        'go': 'golang',
        'ruby': 'ruby'
    };

    // Default starting code blocks
    const defaultCodes = {
        'python': '# Write your Python code here\ndef greet(name):\n    print(f"Hello, {name}!")\n\ngreet("Developer")',
        'javascript': '// Write your JavaScript code here\nfunction greet(name) {\n    console.log(`Hello, ${name}!`);\n}\n\ngreet("Developer");',
        'java': 'public class Main {\n    public static void main(String[] args) {\n        System.out.println("Hello, Developer!");\n    }\n}',
        'cpp': '#include <iostream>\n\nint main() {\n    std::cout << "Hello, Developer!" << std::endl;\n    return 0;\n}'
    };

    // Handle Source Language Change
    sourceLangSelect.addEventListener('change', (e) => {
        const lang = e.target.value;
        const mode = aceModes[lang] || 'javascript';
        editorSource.session.setMode(`ace/mode/${mode}`);
        
        if (Object.values(defaultCodes).includes(editorSource.getValue())) {
            editorSource.setValue(defaultCodes[lang] || '', 1);
        }
    });

    // Handle Target Language Change
    targetLangSelect.addEventListener('change', (e) => {
        const lang = e.target.value;
        const mode = aceModes[lang] || 'javascript';
        editorTarget.session.setMode(`ace/mode/${mode}`);
    });

    const generateBtn = document.getElementById('generate-code-btn');
    const promptInput = document.getElementById('ai-prompt-input');

    generateBtn.addEventListener('click', async () => {
        const promptText = promptInput.value;
        const targetLang = sourceLangSelect.options[sourceLangSelect.selectedIndex].text;

        if (!promptText.trim()) {
            alert('Please enter a description for the code you want to generate.');
            return;
        }

        generateBtn.disabled = true;
        generateBtn.textContent = 'Generating...';
        editorSource.setValue(`# Generating ${targetLang} code for: ${promptText}...`);

        try {
            const response = await fetch('/generate_code', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    prompt: promptText,
                    language: targetLang
                })
            });

            const data = await response.json();

            if (data.error) {
                throw new Error(data.error);
            }

            editorSource.setValue(data.generated_code, 1);

        } catch (error) {
            editorSource.setValue(`# Generation Error: ${error.message}`);
        } finally {
            generateBtn.disabled = false;
            generateBtn.textContent = '🚀 Generate Code';
        }
    });

    // Translate Code logic
    translateBtn.addEventListener('click', async () => {
        const code = editorSource.getValue();
        const sourceLang = sourceLangSelect.options[sourceLangSelect.selectedIndex].text;
        const targetLang = targetLangSelect.options[targetLangSelect.selectedIndex].text;

        if (!code.trim()) {
            editorTarget.setValue('// Please write some code before translating.');
            return;
        }

        translateBtn.disabled = true;
        translateBtn.textContent = 'Translating...';
        editorTarget.setValue(`// Translating from ${sourceLang} to ${targetLang}...`);

        try {
            const response = await fetch('/translate_code', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    code: code,
                    source_lang: sourceLang,
                    target_lang: targetLang
                })
            });

            const data = await response.json();

            if (data.error) {
                throw new Error(data.error);
            }

            editorTarget.setValue(data.translated_code, 1); // 1 clears selection

        } catch (error) {
            editorTarget.setValue(`// Translation Error: ${error.message}`);
        } finally {
            translateBtn.disabled = false;
            translateBtn.textContent = '✨ AI Translate Code';
        }
    });
});
