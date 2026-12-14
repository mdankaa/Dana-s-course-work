import json
from openai import OpenAI

client = OpenAI(
    base_url="https://openrouter.ai/api/v1",
    api_key=""
)

def validate_morphemic_parsing(word_data: dict) -> dict:
    """
    Отправляет запрос к LLM для валидации морфемного разбора.
    Ожидает на вход словарь вида: {"word": "пальто", "parsing": "пальт:ROOT/о:END", "examples": [...]}
    Возвращает словарь: {"is_correct": bool, "explanation": str}
    """

    system_prompt = """
    Ты — эксперт-лингвист по русскому языку. Твоя задача — валидировать морфемный разбор одного существительного.
    Оценка должна строго опираться на принципы Морфемно-орфографического словаря А. Н. Тихонова.

    На вход подаётся JSON с полями:
    - "word": проверяемое слово
    - "parsing": его разбор в формате "морф:РОЛЬ/морф:РОЛЬ/..."
    - "examples": список словарей с примерами похожих разборов (каждый содержит "word" и "parsing").

    Учитывай, что самого проверяемого слова может не быть в словаре (неологизм, редкое слово) — тогда применяй правила выделения морфем по аналогии с приведёнными примерами.

    Верни ответ СТРОГО в формате JSON с двумя полями:
    1. "is_correct" (boolean): true, если разбор абсолютно верен, и false, если есть хотя бы малейшая ошибка.
    2. "explanation" (string): если разбор некорректный — подробно объясни ошибку, сошлись на подходящий пример и напиши правильный вариант; если разбор верный — верни пустую строку "".
    """

    user_content = json.dumps(word_data, ensure_ascii=False)

    try:
        response = client.chat.completions.create(
            model="google/gemini-3-flash-preview",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content}
            ],
            response_format={"type": "json_object"},
            temperature=0.1
        )

        result_str = response.choices[0].message.content
        result_dict = json.loads(result_str)
        return result_dict

    except Exception as e:
        print(f"Ошибка при обращении к API: {e}")
        return {"is_correct": False, "explanation": f"API Error: {str(e)}"}

test_data = 

if __name__ == "__main__":
    print(f"Начинаем валидацию {len(test_data)} слов...\n")

    for item in test_data:
        print(f"--- Проверяем: {item['word']} ---")
        print(f"Разбор: {item['parsing']}")

        result = validate_morphemic_parsing(item)

        status = "✅ ВЕРНО" if result.get("is_correct") else "❌ ОШИБКА"
        print(f"Результат: {status}")

        if result.get("explanation"):
            print(f"Комментарий: {result['explanation']}")

        print("-" * 40 + "\n")