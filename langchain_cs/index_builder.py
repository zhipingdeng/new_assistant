"""
从 Word 文档构建 FAISS 向量库（基于根目录 `index.py` 的解析与入库流程）。
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import List

from langchain_community.document_loaders import UnstructuredWordDocumentLoader
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_ollama import OllamaEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

if __name__ == "__main__":
    from config import DEFAULT_KNOWLEDGE_DOC, FAISS_DIR, OLLAMA_BASE_URL, OLLAMA_EMBED_MODEL
else:
    from langchain_cs.config import DEFAULT_KNOWLEDGE_DOC, FAISS_DIR, OLLAMA_BASE_URL, OLLAMA_EMBED_MODEL


def parse_legal_document(text: str) -> List[Document]:
    """按「编/章/节/条」结构解析法条类文档为父文档块。"""
    # 在编/章/节/条标记前插入换行，确保每段独占一行
    num = r"[一二三四五六七八九十百千\d]+"
    text = re.sub(rf"(?<!\n)(第{num}[编章节条])", r"\n\1", text)
    lines = text.split("\n")
    parent_docs: list[Document] = []

    current_bian, current_zhang, current_jie = "", "", ""
    current_tiao_title, current_tiao_content = "", []

    re_bian = re.compile(rf"^第{num}编\s+(.*)$")
    re_zhang = re.compile(rf"^第{num}章\s+(.*)$")
    re_jie = re.compile(rf"^第{num}节\s+(.*)$")
    re_tiao = re.compile(rf"^(第{num}条)\s+(.*)$")

    def save_tiao():
        nonlocal current_tiao_title, current_tiao_content
        if current_tiao_title:
            hierarchy = " - ".join(filter(None, [current_bian, current_zhang, current_jie]))
            context_prefix = f"[{hierarchy}] " if hierarchy else ""
            full_content = "\n".join(current_tiao_content)
            final_text = f"{context_prefix}{current_tiao_title}：{full_content}"
            parent_docs.append(
                Document(
                    page_content=final_text,
                    metadata={"hierarchy": hierarchy, "article": current_tiao_title},
                )
            )

    for line in lines:
        line = line.strip()
        if not line or line in ("目　　录", "附　　则"):
            continue
        if re_bian.match(line):
            current_bian = line
            current_zhang, current_jie = "", ""
        elif re_zhang.match(line):
            current_zhang = line
            current_jie = ""
        elif re_jie.match(line):
            current_jie = line
        else:
            tiao_match = re_tiao.match(line)
            if tiao_match:
                save_tiao()
                current_tiao_title = tiao_match.group(1)
                current_tiao_content = (
                    [tiao_match.group(2)] if tiao_match.group(2) else []
                )
            elif current_tiao_title:
                current_tiao_content.append(line)

    save_tiao()
    return parent_docs


def load_documents_from_docx(path: str | Path) -> list[Document]:
    path = Path(path)
    loader = UnstructuredWordDocumentLoader(str(path), mode="single", strategy="fast")
    words = loader.load()
    raw_text = words[0].page_content

    # 先尝试按法律条文结构解析
    docs = parse_legal_document(raw_text)
    if docs:
        return docs

    # 非法律条文格式的文档，按通用方式分块
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=50,
        separators=["\n\n", "\n", "。", "；", "，", " ", ""],
    )
    return splitter.create_documents([raw_text])


def build_embeddings():
    return OllamaEmbeddings(
        model=OLLAMA_EMBED_MODEL,
        base_url=OLLAMA_BASE_URL,
    )


def save_faiss_index(
    texts: list[Document],
    out_dir: str | Path | None = None,
    embeddings=None,
) -> FAISS:
    embeddings = embeddings or build_embeddings()
    out = Path(out_dir or FAISS_DIR)
    out.parent.mkdir(parents=True, exist_ok=True)
    vectorstore = FAISS.from_documents(texts, embeddings)
    vectorstore.save_local(str(out))
    return vectorstore


def load_documents_from_directory(dir_path: str | Path) -> list[Document]:
    """加载目录下所有 .docx 文件并解析为文档块。"""
    dir_path = Path(dir_path)
    all_docs: list[Document] = []
    docx_files = sorted(dir_path.glob("*.docx"))
    if not docx_files:
        raise FileNotFoundError(f"目录下未找到 .docx 文件: {dir_path}")
    for f in docx_files:
        print(f"  加载: {f.name}")
        docs = load_documents_from_docx(f)
        for d in docs:
            d.metadata["source"] = f.name
        all_docs.extend(docs)
    return all_docs


def main():
    knowledge_dir = DEFAULT_KNOWLEDGE_DOC.parent
    if knowledge_dir.is_dir() and list(knowledge_dir.glob("*.docx")):
        print(f"从知识库目录加载文档: {knowledge_dir}")
        texts = load_documents_from_directory(knowledge_dir)
    elif DEFAULT_KNOWLEDGE_DOC.is_file():
        texts = load_documents_from_docx(DEFAULT_KNOWLEDGE_DOC)
    else:
        raise FileNotFoundError(
            f"未找到知识库文档，请在 {knowledge_dir} 目录下放置 .docx 文件"
        )
    vs = save_faiss_index(texts)
    print(f"共解析 {len(texts)} 个文档块")
    print("存储的向量总数：", vs.index.ntotal)
    print("向量库路径：", FAISS_DIR)


if __name__ == "__main__":
    main()
