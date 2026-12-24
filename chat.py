import json
import httpx
import streamlit as st

st.title("Local LLM Chat")
model = st.sidebar.text_input("Model", "llama3.2")

def answer(prompt):
    try:
        with httpx.stream("POST", "http://localhost:8001/api/generate",
                          json={"model": model, "prompt": prompt}, timeout=300) as res:
            res.raise_for_status()
            for line in res.iter_lines():
                chunk = json.loads(line)
                if "error" in chunk:
                    st.error(chunk["error"])
                else:
                    yield chunk.get("response", "")
    except httpx.HTTPError as e:
        st.error(f"Cannot reach the proxy. Is it running? ({e})")

if prompt := st.chat_input("Ask something"):
    st.chat_message("user").write(prompt)
    st.chat_message("assistant").write_stream(answer(prompt))
