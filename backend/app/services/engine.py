from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from ..services.rag_store import get_vector_db

def reconcile_claim(bill_data):
    llm = ChatGoogleGenerativeAI(model="gemini-1.5-flash")
    db = get_vector_db()
    results = []

    for item in bill_data.items:
        # 1. RETRIEVE: Using both description and code for better accuracy
        query = f"Coverage and exclusions for {item.service_description} (Code: {item.service_code})"
        docs = db.similarity_search(query, k=3)
        
        context = ""
        citations = []
        for d in docs:
            # Docling stores page info inside 'dl_meta'
            page = d.metadata.get("dl_meta", {}).get("page_no", "Unknown")
            context += f"[Policy Page {page}]: {d.page_content}\n\n"
            citations.append(page)

        # 2. REASONING: Highly specific rules
        prompt = ChatPromptTemplate.from_template("""
        You are a Health Insurance Auditor. Compare the Bill Item to the Policy Context.
        
        BILL ITEM: {service} (Code: {code}) at ${cost}
        POLICY CONTEXT: {context}
        
        DECISION RULES:
        1. If the policy explicitly excludes this service or code, REJECT.
        2. If the cost exceeds a limit/cap mentioned in the policy, PARTIALLY APPROVE and explain.
        3. If covered and within limits, APPROVE.
        
        Format your response as:
        Status: [Decision]
        Reason: [Explanation]
        Citation: [Policy Page X]
        """)

        # 3. EXECUTE
        chain = prompt | llm
        response = chain.invoke({
            "service": item.service_description, 
            "code": item.service_code,
            "cost": item.cost, 
            "context": context
        })
        
        results.append({
            "item": item.service_description,
            "decision": response.content,
            "pages_referenced": list(set(citations)) # Removes duplicates
        })

    return results