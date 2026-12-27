"""Customer copy. Only approved templates can leave the agent."""

import re

LANGS = ["en", "hinglish", "hi", "ta"]
COPY = {
    "CUSTOMER_NOT_REACHABLE": "We missed you. Which day and time should we try again?|Aapse contact nahi hua. Dobara kis din aur time aayein?|आपसे संपर्क नहीं हुआ। दोबारा कब आएँ?|உங்களைத் தொடர்பு கொள்ள முடியவில்லை. மீண்டும் எப்போது வரலாம்?",
    "FUTURE_DELIVERY_REQUESTED": "You asked for a later delivery. Pick a day and slot.|Aapne baad ki delivery maangi. Din aur time batayein.|आपने बाद में डिलीवरी माँगी थी। दिन और समय बताएँ।|பிறகு வரச் சொன்னீர்கள். நாள் மற்றும் நேரம் சொல்லுங்கள்.",
    "CUSTOMER_REFUSED": "Delivery was declined. Do you want another attempt or a return?|Delivery mana hui thi. Dobara bhejein ya return karein?|डिलीवरी मना हुई थी। दोबारा भेजें या वापस करें?|டெலிவரி மறுக்கப்பட்டது. மீண்டும் அனுப்பவா அல்லது திருப்பவா?",
    "COD_NOT_READY": "Cash was unavailable. Switch to prepaid or choose another slot?|Cash nahi tha. Online pay karna hai ya doosra slot chahiye?|नकद उपलब्ध नहीं था। ऑनलाइन भुगतान या नया समय चुनें।|பணம் தயாராக இல்லை. ஆன்லைனில் செலுத்தவா அல்லது நேரம் மாற்றவா?",
    "ADDRESS_ISSUE": "Please share the house number and street, a nearby landmark and 6-digit PIN code.|House number, street, landmark aur 6 digit pincode bhejein.|घर नंबर, सड़क, पास की निशानी और 6 अंकों का पिनकोड भेजें।|வீட்டு எண், தெரு, அருகிலுள்ள அடையாளம் மற்றும் 6 இலக்க அஞ்சல் குறியீடு அனுப்பவும்.",
    "land": "What landmark is nearby?|Paas ka landmark batayein.|पास की निशानी बताएँ।|அருகில் என்ன அடையாளம் உள்ளது?",
    "pin": "Please send a serviceable six-digit PIN code.|Serviceable 6 digit pincode bhejein.|सेवा वाले क्षेत्र का 6 अंकों का पिनकोड भेजें।|சேவை உள்ள ஆறு இலக்க அஞ்சல் குறியீட்டை அனுப்பவும்.",
    "slot": "Choose today through the next 3 days except Sundays, morning, afternoon or evening.|Aaj se 3 din tak, Sunday chhodkar, subah, dopahar ya shaam batayein.|आज से अगले 3 दिन में रविवार छोड़कर सुबह, दोपहर या शाम चुनें।|இன்று முதல் 3 நாட்களுக்குள் ஞாயிறு தவிர காலை, மதியம் அல்லது மாலை தேர்வு செய்யவும்.",
    "confirm": "Please confirm (yes/no)|Confirm karein (haan/nahi)|पुष्टि करें (हाँ/नहीं)|உறுதி செய்யவும் (ஆம்/இல்லை)",
    "rto": "Return this parcel to the seller|Parcel seller ko wapas bhejein|पार्सल विक्रेता को लौटाएँ|பார்சலை விற்பனையாளருக்குத் திருப்பவும்",
    "prepaid": "Switch to prepaid and request a payment link from the carrier|Prepaid karein aur courier se payment link mangayein|प्रीपेड करें और कूरियर से भुगतान लिंक माँगें|ஆன்லைன் கட்டணத்திற்கு மாற்றி கட்டண இணைப்பைக் கோரவும்",
    "address_update": "Update address|Pata badlein|पता बदलें|முகவரியை மாற்றவும்",
    "reattempt": "Request delivery|Delivery maangein|डिलीवरी का अनुरोध|டெலிவரி கோரிக்கை",
    "morning": "morning|subah|सुबह|காலை",
    "afternoon": "afternoon|dopahar|दोपहर|மதியம்",
    "evening": "evening|shaam|शाम|மாலை",
    "done": "Confirmed. Thank you.|Confirm ho gaya. Shukriya.|पुष्टि हो गई। धन्यवाद।|உறுதி செய்யப்பட்டது. நன்றி.",
    "no_promise": "I can only help with delivery. I cannot offer refunds, discounts or free delivery.|Sirf delivery mein madad kar sakta hoon. Refund, discount ya free delivery nahi de sakta.|मैं केवल डिलीवरी में मदद कर सकता हूँ। रिफंड, छूट या मुफ्त डिलीवरी नहीं दे सकता।|டெலிவரிக்கு மட்டுமே உதவ முடியும். பணத்திருப்பம், தள்ளுபடி அல்லது இலவச டெலிவரி வழங்க முடியாது.",
    "redirect": "Let's stick to this delivery.|Sirf is delivery ki baat karein.|इस डिलीवरी की बात करें।|இந்த டெலிவரி பற்றி மட்டும் பேசலாம்.",
    "close_politely": "Sorry for the trouble. I’ll close this chat now.|Pareshani ke liye maafi. Chat yahin band karte hain.|असुविधा के लिए खेद है। बातचीत यहीं समाप्त करते हैं।|சிரமத்திற்கு மன்னிக்கவும். உரையாடலை முடிக்கிறேன்.",
    "remind": "One reminder about your delivery.|Delivery ka ek reminder.|डिलीवरी के बारे में एक याद दिलाना।|டெலிவரி குறித்த ஒரு நினைவூட்டல்.",
    "help": "Our delivery desk will review this.|Hamari team check karegi.|हमारी टीम इसकी जाँच करेगी।|எங்கள் குழு இதைச் சரிபார்க்கும்.",
    "wait": "Awaiting carrier confirmation. Please don’t submit again.|Courier ki confirmation baaki hai. Dobara na bhejein.|कूरियर की पुष्टि बाकी है। फिर न भेजें।|உறுதிப்படுத்தல் நிலுவையில் உள்ளது. மீண்டும் அனுப்ப வேண்டாம்.",
    "thanks": "Thanks for waiting. I’m checking your shipment.|Shukriya, shipment check kar raha hoon.|धन्यवाद। मैं पार्सल की जाँच कर रहा हूँ।|நன்றி. உங்கள் பார்சலைச் சரிபார்க்கிறேன்.",
}


def say(s, k):
    return COPY[k].split("|")[LANGS.index(s["lang"])]


def detect(t, old):
    if re.search("[஀-௿]", t):
        return "ta"
    if re.search("[ऀ-ॿ]", t):
        return "hi"
    if re.search(
        r"\b(kal|aaj|parso[n]?|hai|nahi|haan|chahiye|hoon|kya|karo|bhej|shaam|subah|doosra|karna|do toh|lunga|bhai|tha|galat|kaun|batao|bekaar|paas)\b",
        t,
    ):
        return "hinglish"
    if re.search(
        r"\b(yes|tomorrow|today|please|address|cash|cancel|never|want|can|next|morning|evening|return|you|give|what|send|confirm|wrong|pay|day|i)\b",
        t,
    ):
        return "en"
    return old
