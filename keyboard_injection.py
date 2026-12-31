# keyboard_injection.py
# موديول حقن الضغطات (Modular Payload)
# يعتمد على مكتبة keyboard للكتابة في لوحة مفاتيح الجهاز المستهدف

import keyboard

def inject_keys(text):
    """
    يكتب النص المعطى على لوحة مفاتيح الجهاز المستهدف.
    يستخدم مكتبة keyboard لضغطات منخفضة المستوى.
    """
    try:
        # keyboard.write يقوم بكتابة النص واضافته للسجل
        keyboard.write(text)
        return True
    except Exception as e:
        # في حال الفشل (مثلاً عدم توفر التركيز)، نرجع False
        print(f"Error injecting keys: {e}")
        return False

# يمكن استيراد الدالة واستخدامها كالتالي:
# from keyboard_injection import inject_keys
# inject_keys("مرحباً")
