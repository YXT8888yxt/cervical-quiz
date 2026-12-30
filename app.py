import json
from pathlib import Path

import pandas as pd
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
QUESTION_FILE = BASE_DIR / "questions.json"

st.set_page_config(
    page_title="颈椎健康闯关答题助手",
    page_icon="🦴",
    layout="centered",
)

DEFAULT_STATE = {
    "started": False,
    "current_index": 0,
    "answers": [],
    "submitted": False,
    "selected": None,
    "finished": False,
}


def init_state():
    for key, value in DEFAULT_STATE.items():
        if key not in st.session_state:
            st.session_state[key] = value


def load_questions():
    with open(QUESTION_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def reset_quiz():
    for key, value in DEFAULT_STATE.items():
        st.session_state[key] = value


def is_correct(question, selected):
    answer = question["answer"]
    if question["type"] == "multiple":
        return sorted(selected) == sorted(answer)
    return selected == answer


def format_answer(question, selected):
    options = question["options"]
    answer = question["answer"]

    def labels(indexes):
        if isinstance(indexes, int):
            indexes = [indexes]
        return "、".join(f"{chr(65 + i)}. {options[i]}" for i in indexes)

    selected_text = labels(selected) if selected else "未作答"
    return selected_text, labels(answer)


def show_intro(questions):
    st.title("🦴 颈椎健康闯关答题助手")
    st.caption("认知自测 · 知识学习 · 场景训练 · 错题复盘")

    st.info(
        "本助手仅用于颈椎健康科普和知识测试，不能替代医生诊断。"
        "若出现持续手麻、肢体无力、走路不稳、大小便异常或外伤后颈痛，请及时线下就医。"
    )

    st.subheader("闯关流程")
    st.write("1. 先完成认知自测，了解常见误区。")
    st.write("2. 逐题作答，查看答案、解析和预防建议。")
    st.write("3. 完成后生成得分、薄弱知识点和错题本。")

    st.metric("题目数量", len(questions))
    st.metric("题型", "单选 / 判断 / 多选")

    if st.button("开始闯关", type="primary", use_container_width=True):
        st.session_state.started = True
        st.rerun()


def show_question(questions):
    index = st.session_state.current_index
    question = questions[index]
    total = len(questions)

    progress = (index + 1) / total
    st.progress(progress)
    st.caption(f"第 {index + 1} / {total} 题 · {question['stage']} · {question['tag']}")

    st.subheader(question["question"])

    if question["type"] == "multiple":
        selected = st.multiselect(
            "请选择所有正确选项",
            options=list(range(len(question["options"]))),
            format_func=lambda i: f"{chr(65 + i)}. {question['options'][i]}",
            key=f"selection_{question['id']}",
        )
    else:
        selected = st.radio(
            "请选择答案",
            options=list(range(len(question["options"]))),
            format_func=lambda i: f"{chr(65 + i)}. {question['options'][i]}",
            key=f"selection_{question['id']}",
        )

    col1, col2 = st.columns(2)
    with col1:
        submit = st.button("提交答案", type="primary", use_container_width=True)
    with col2:
        if st.button("跳过本题", use_container_width=True):
            st.session_state.answers.append({
                "question_id": question["id"],
                "selected": [],
                "correct": False,
                "skipped": True,
            })
            next_question(questions)

    if submit:
        if selected is None or selected == []:
            st.warning("请先选择答案，或点击“跳过本题”。")
            return

        correct = is_correct(question, selected)
        st.session_state.answers.append({
            "question_id": question["id"],
            "selected": selected if isinstance(selected, list) else [selected],
            "correct": correct,
            "skipped": False,
        })
        st.session_state.submitted = True
        st.session_state.selected = selected
        st.rerun()

    if st.session_state.submitted:
        selected = st.session_state.selected
        correct = is_correct(question, selected)
        selected_text, answer_text = format_answer(question, selected)

        if correct:
            st.success("回答正确！")
        else:
            st.error("回答错误，继续看解析。")

        st.write(f"**你的答案：** {selected_text}")
        st.write(f"**正确答案：** {answer_text}")
        st.write(f"**解析：** {question['explanation']}")
        st.write(f"**预防建议：** {question['advice']}")

        if st.button("下一题", type="primary", use_container_width=True):
            next_question(questions)


def next_question(questions):
    st.session_state.current_index += 1
    st.session_state.submitted = False
    st.session_state.selected = None

    if st.session_state.current_index >= len(questions):
        st.session_state.finished = True
    st.rerun()


def build_result(questions):
    answers = st.session_state.answers
    question_map = {q["id"]: q for q in questions}
    correct_count = sum(item["correct"] for item in answers)
    total = len(questions)
    score = round(correct_count / total * 100)

    tag_stats = {}
    wrong_items = []

    for item in answers:
        q = question_map[item["question_id"]]
        tag = q["tag"]
        if tag not in tag_stats:
            tag_stats[tag] = {"correct": 0, "total": 0}
        tag_stats[tag]["total"] += 1
        if item["correct"]:
            tag_stats[tag]["correct"] += 1
        else:
            wrong_items.append((q, item))

    return score, correct_count, tag_stats, wrong_items


def show_result(questions):
    score, correct_count, tag_stats, wrong_items = build_result(questions)

    st.title("🎯 闯关结果")
    st.metric("得分", f"{score} 分")
    st.metric("答对题数", f"{correct_count} / {len(questions)}")

    if score >= 90:
        st.success("你的颈椎健康意识很好，继续保持正确姿势和定期活动。")
    elif score >= 70:
        st.info("你已经掌握了大部分知识，建议重点复习错题对应的知识点。")
    else:
        st.warning("建议先学习错题解析，再重新闯关，重点纠正常见误区。")

    st.subheader("薄弱知识点")
    rows = []
    for tag, stat in tag_stats.items():
        accuracy = round(stat["correct"] / stat["total"] * 100)
        rows.append({
            "知识点": tag,
            "正确率": f"{accuracy}%",
            "答对/总数": f"{stat['correct']}/{stat['total']}",
        })
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    st.subheader("错题本")
    if not wrong_items:
        st.success("全部答对，没有错题！")
    else:
        for q, item in wrong_items:
            selected_text, answer_text = format_answer(q, item["selected"])
            with st.expander(f"第 {q['id']} 题：{q['question']}"):
                st.write(f"**你的答案：** {selected_text}")
                st.write(f"**正确答案：** {answer_text}")
                st.write(f"**解析：** {q['explanation']}")
                st.write(f"**建议：** {q['advice']}")

    st.subheader("个性化健康建议")
    weak_tags = [
        tag for tag, stat in tag_stats.items()
        if stat["correct"] / stat["total"] < 0.7
    ]

    advice_map = {
        "姿势与预防": "每 30～40 分钟起身活动，屏幕尽量与视线平齐，保持腰背挺直。",
        "疾病认知": "颈痛不等于一定是颈椎病，持续或反复症状应就医评估。",
        "疾病类型": "留意手臂放射痛、麻木、无力等表现，不要只按普通肌肉酸痛处理。",
        "危险信号": "出现持续手麻、肢体无力、走路不稳、大小便异常等情况，应尽快就医。",
        "治疗误区": "避免暴力扳颈、盲目牵引和长期重手法按摩，治疗前应经过专业评估。",
        "睡眠与姿势": "选择能支撑颈椎自然曲度的枕头，避免过高、过低或过软。",
        "颈椎结构": "了解颈椎由椎体、椎间盘、韧带、肌肉和神经等组成，有助于理解劳损机制。",
    }

    if weak_tags:
        for tag in weak_tags:
            st.write(f"- **{tag}：** {advice_map.get(tag, '建议复习对应题目解析。')}")
    else:
        st.write("- 目前没有明显薄弱项，继续保持定时活动、合理用眼和安全运动。")

    st.divider()
    st.caption("本结果仅用于健康科普，不能替代医生诊断或治疗。")

    if st.button("重新闯关", type="primary", use_container_width=True):
        reset_quiz()
        st.rerun()


def main():
    init_state()
    questions = load_questions()

    if not st.session_state.started:
        show_intro(questions)
    elif st.session_state.finished:
        show_result(questions)
    else:
        show_question(questions)


if __name__ == "__main__":
    main()