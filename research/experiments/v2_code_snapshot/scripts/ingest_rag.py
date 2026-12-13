from backend.app.config.settings import Settings
from backend.app.rag.retriever import KnowledgeIndex, load_documents

if __name__ == '__main__':
    index = KnowledgeIndex(Settings())
    try:
        print(f'Indexed {index.index(load_documents())} chunks ({index.mode})')
    finally:
        index.close()
