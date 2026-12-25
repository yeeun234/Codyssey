#!/usr/bin/env python3
"""Generate the n8n workflows in workflow/ from src/*.js and prompts/*.txt.

- subtitle-form.n8n.json     : browser form -> zip download (main tool, has Code nodes)
- subtitle-webhook.n8n.json  : POST /webhook/subtitle -> JSON (terminal/API use)
- subtitle-compare.n8n.json  : POST /webhook/compare, no Code nodes. Same design as the Make scenario,
                               used for the n8n vs Make comparison.

n8n does not allow a Form Trigger and a Respond to Webhook node in one workflow,
so the form and the webhook API are separate workflows.
"""
import json
from pathlib import Path

root = Path(__file__).parent
read = lambda p: (root / p).read_text(encoding="utf-8")
parse_js, srt_js, files_js = read("src/parse.js"), read("src/build-srt.js"), read("src/make-files.js")
compare_prompt = read("prompts/compare-system-prompt.txt").strip()

API_URL = "https://copa.codyssey.kr/v1/chat/completions"
MODEL = "gpt-5.4-mini"


def link(a, b, out=0):
    return (a, out, b)


def connections(links):
    conns = {}
    for a, out, b in links:
        main = conns.setdefault(a, {"main": []})["main"]
        while len(main) <= out:
            main.append([])
        main[out].append({"node": b, "type": "main", "index": 0})
    return conns


def code(name, js, pos):
    return {"parameters": {"jsCode": js}, "name": name, "type": "n8n-nodes-base.code", "typeVersion": 2, "position": pos}


def llm(name, json_body, pos):
    return {
        "parameters": {
            "method": "POST",
            "url": API_URL,
            "authentication": "predefinedCredentialType",
            "nodeCredentialType": "openAiApi",
            "sendBody": True,
            "specifyBody": "json",
            "jsonBody": json_body,
            "options": {"timeout": 180000},
        },
        "name": name,
        "type": "n8n-nodes-base.httpRequest",
        "typeVersion": 4.2,
        "position": pos,
        "retryOnFail": True,
        "maxTries": 3,
        "waitBetweenTries": 2000,
    }


def if_gt0(name, left, pos):
    return {
        "parameters": {
            "conditions": {
                "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "loose", "version": 2},
                "conditions": [
                    {
                        "id": "gt0",
                        "leftValue": left,
                        "rightValue": 0,
                        "operator": {"type": "number", "operation": "gt"},
                    }
                ],
                "combinator": "and",
            },
            "looseTypeValidation": True,
            "options": {},
        },
        "name": name,
        "type": "n8n-nodes-base.if",
        "typeVersion": 2.2,
        "position": pos,
    }


def zip_node(name, props, pos):
    return {
        "parameters": {
            "operation": "compress",
            "binaryPropertyName": props,
            "outputFormat": "zip",
            "fileName": "subtitles.zip",
            "binaryPropertyOutput": "data",
        },
        "name": name,
        "type": "n8n-nodes-base.compression",
        "typeVersion": 1.1,
        "position": pos,
    }


def form_done(name, title, message, pos):
    return {
        "parameters": {
            "operation": "completion",
            "respondWith": "returnBinary",
            "completionTitle": title,
            "completionMessage": message,
            "inputDataFieldName": "data",
            "options": {},
        },
        "name": name,
        "type": "n8n-nodes-base.form",
        "typeVersion": 2.3,
        "position": pos,
    }


def respond(name, body, pos):
    return {
        "parameters": {"respondWith": "json", "responseBody": body, "options": {}},
        "name": name,
        "type": "n8n-nodes-base.respondToWebhook",
        "typeVersion": 1.1,
        "position": pos,
    }


def webhook(path, webhook_id, pos=(0, 0)):
    return {
        "parameters": {"httpMethod": "POST", "path": path, "responseMode": "responseNode", "options": {}},
        "name": "Webhook",
        "type": "n8n-nodes-base.webhook",
        "typeVersion": 2,
        "position": list(pos),
        "webhookId": webhook_id,
    }


LLM_BODY = "={{ JSON.stringify($json.requestBody) }}"

# ---------- 1) Form workflow (main tool) ----------
form_nodes = [
    {
        "parameters": {
            "formTitle": "한국어 자막 → KO / EN / ZH SRT",
            "formDescription": "한국어 자막을 붙여넣으세요. 자막 사이는 빈 줄로 구분하고, 빈 줄이 없으면 한 줄이 자막 1개입니다. 타임코드(00:00:01,000 --> 00:00:03,000)는 선택입니다. 완료되면 zip 파일이 다운로드됩니다.",
            "formFields": {
                "values": [
                    {"fieldLabel": "Korean subtitles", "fieldType": "textarea", "requiredField": True},
                    {
                        "fieldLabel": "Chinese type",
                        "fieldType": "dropdown",
                        "fieldOptions": {"values": [{"option": "Simplified"}, {"option": "Traditional"}]},
                        "requiredField": True,
                    },
                ]
            },
            "options": {},
        },
        "name": "Subtitle Form",
        "type": "n8n-nodes-base.formTrigger",
        "typeVersion": 2.2,
        "position": [0, 0],
        "webhookId": "subtitle-form",
    },
    code("Parse & Build Request", parse_js, [240, 0]),
    llm("Translate (OpenAI)", LLM_BODY, [480, 0]),
    code("Validate & Build SRT", srt_js, [720, 0]),
    if_gt0("교정 있음?", "={{ $json.correctedCount }}", [960, 0]),
    code("교정내역 포함 파일 만들기", files_js, [1200, -120]),
    zip_node("Zip (SRT 3개 + 교정내역)", "ko,en,zh,changes", [1440, -120]),
    form_done(
        "완료 - 교정 있음",
        "=완료! 한국어 {{ $('Validate & Build SRT').first().json.correctedCount }}줄을 교정했어요",
        "subtitles.zip에 KO / EN / ZH SRT와 corrections.txt(교정 내역)가 들어 있습니다.",
        [1680, -120],
    ),
    code("SRT 파일 만들기", files_js, [1200, 120]),
    zip_node("Zip (SRT 3개)", "ko,en,zh", [1440, 120]),
    form_done(
        "완료 - 교정 없음",
        "완료! 고칠 한국어가 없었어요",
        "subtitles.zip에 KO / EN / ZH SRT가 들어 있습니다. 한국어는 원문 그대로입니다.",
        [1680, 120],
    ),
]
form_wf = {
    "name": "Subtitle Form: Korean -> KO/EN/ZH SRT",
    "nodes": form_nodes,
    "connections": connections([
        link("Subtitle Form", "Parse & Build Request"),
        link("Parse & Build Request", "Translate (OpenAI)"),
        link("Translate (OpenAI)", "Validate & Build SRT"),
        link("Validate & Build SRT", "교정 있음?"),
        link("교정 있음?", "교정내역 포함 파일 만들기", 0),
        link("교정내역 포함 파일 만들기", "Zip (SRT 3개 + 교정내역)"),
        link("Zip (SRT 3개 + 교정내역)", "완료 - 교정 있음"),
        link("교정 있음?", "SRT 파일 만들기", 1),
        link("SRT 파일 만들기", "Zip (SRT 3개)"),
        link("Zip (SRT 3개)", "완료 - 교정 없음"),
    ]),
    "settings": {"executionOrder": "v1"},
}

# ---------- 2) Webhook API workflow ----------
api_body = "={{ { cueCount: $json.cueCount, correctedCount: $json.correctedCount, changes: $json.changesText, ko: $json.ko, en: $json.en, zh: $json.zh } }}"
webhook_wf = {
    "name": "Subtitle Webhook API: Korean -> KO/EN/ZH SRT",
    "nodes": [
        webhook("subtitle", "subtitle-ko-en-zh"),
        code("Parse & Build Request", parse_js, [240, 0]),
        llm("Translate (OpenAI)", LLM_BODY, [480, 0]),
        code("Validate & Build SRT", srt_js, [720, 0]),
        respond("Respond to Webhook", api_body, [960, 0]),
    ],
    "connections": connections([
        link("Webhook", "Parse & Build Request"),
        link("Parse & Build Request", "Translate (OpenAI)"),
        link("Translate (OpenAI)", "Validate & Build SRT"),
        link("Validate & Build SRT", "Respond to Webhook"),
    ]),
    "settings": {"executionOrder": "v1"},
}

# ---------- 3) Comparison workflow (no Code nodes, same design as Make) ----------
compare_body = (
    "={{ JSON.stringify({ model: '" + MODEL + "', messages: ["
    "{ role: 'system', content: " + json.dumps(compare_prompt, ensure_ascii=False).replace("{{", "{ {") + " }, "
    "{ role: 'user', content: $json.body.text } ] }) }}"
)
parse_expr = "={{ JSON.parse($json.choices[0].message.content.trim().replace(/^```(json)?/, '').replace(/```$/, '')) }}"
compare_resp = lambda status: (
    "={{ { status: '" + status + "', corrected_count: $json.ai.corrected_count, changes: $json.ai.changes, "
    "ko_srt: $json.ai.ko_srt, en_srt: $json.ai.en_srt, zh_srt: $json.ai.zh_srt } }}"
)
compare_wf = {
    "name": "Compare (no-code): Korean -> KO/EN/ZH SRT",
    "nodes": [
        webhook("compare", "subtitle-compare"),
        llm("AI 교정·번역", compare_body, [240, 0]),
        {
            "parameters": {
                "mode": "manual",
                "assignments": {"assignments": [{"id": "ai", "name": "ai", "type": "object", "value": parse_expr}]},
                "options": {},
            },
            "name": "AI 결과 꺼내기",
            "type": "n8n-nodes-base.set",
            "typeVersion": 3.4,
            "position": [480, 0],
        },
        if_gt0("교정 있음?", "={{ $json.ai.corrected_count }}", [720, 0]),
        respond("응답 - 교정 있음", compare_resp("교정 있음"), [960, -120]),
        respond("응답 - 교정 없음", compare_resp("교정 없음"), [960, 120]),
    ],
    "connections": connections([
        link("Webhook", "AI 교정·번역"),
        link("AI 교정·번역", "AI 결과 꺼내기"),
        link("AI 결과 꺼내기", "교정 있음?"),
        link("교정 있음?", "응답 - 교정 있음", 0),
        link("교정 있음?", "응답 - 교정 없음", 1),
    ]),
    "settings": {"executionOrder": "v1"},
}

out = root / "workflow"
out.mkdir(exist_ok=True)
for name, wf in (
    ("subtitle-form.n8n.json", form_wf),
    ("subtitle-webhook.n8n.json", webhook_wf),
    ("subtitle-compare.n8n.json", compare_wf),
):
    (out / name).write_text(json.dumps(wf, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", out / name)
