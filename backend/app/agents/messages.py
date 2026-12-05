"""Every citizen-facing sentence the agents write, in English and Telugu. Rules, fees and eligibility
never appear here: those come only from verified documents or the database."""

T = {
 "help": {
  "en": "I can answer questions about government services, help you apply, check your documents, book or change an appointment, take a test-mode payment and track an application. What would you like to do?",
  "te": "నేను ప్రభుత్వ సేవల గురించి ప్రశ్నలకు సమాధానం ఇవ్వగలను, దరఖాస్తు చేయడంలో, పత్రాలను తనిఖీ చేయడంలో, అపాయింట్‌మెంట్ బుక్ చేయడం లేదా మార్చడంలో, టెస్ట్ మోడ్ చెల్లింపులో మరియు దరఖాస్తు స్థితిని తెలుసుకోవడంలో సహాయపడగలను. మీరు ఏమి చేయాలనుకుంటున్నారు?"},
 "choose_service": {
  "en": "Which service do you mean? Reply with a number:\n{list}",
  "te": "మీరు ఏ సేవ గురించి అడుగుతున్నారు? సంఖ్యతో రిప్లై ఇవ్వండి:\n{list}"},
 "ask_field": {"en": "Please tell me: {label} (say cancel to stop)", "te": "దయచేసి చెప్పండి: {label} (ఆపడానికి రద్దు అని చెప్పండి)"},
 "hint_date": {"en": " (format DD/MM/YYYY)", "te": " (DD/MM/YYYY రూపంలో)"},
 "hint_number": {"en": " (numbers only)", "te": " (సంఖ్యలు మాత్రమే)"},
 "invalid": {"en": "That does not look right. ", "te": "ఇది సరిగ్గా లేదు. "},
 "need_documents": {
  "en": "Your details are complete. Please upload these documents on the web portal, then tell me when you are done: {list}",
  "te": "మీ వివరాలు పూర్తయ్యాయి. దయచేసి ఈ పత్రాలను వెబ్ పోర్టల్‌లో అప్‌లోడ్ చేసి, పూర్తయిన తర్వాత నాకు చెప్పండి: {list}"},
 "review_header": {"en": "Please review your application for {service}:", "te": "{service} కోసం మీ దరఖాస్తును దయచేసి సమీక్షించండి:"},
 "confirm_submit": {
  "en": "Reply YES to submit this application, or NO to stop. Nothing is submitted until you confirm.",
  "te": "ఈ దరఖాస్తును సమర్పించడానికి అవును అని, ఆపడానికి కాదు అని రిప్లై ఇవ్వండి. మీరు నిర్ధారించే వరకు ఏదీ సమర్పించబడదు."},
 "reconfirm": {"en": "I need a clear YES or NO. ", "te": "నాకు స్పష్టమైన అవును లేదా కాదు కావాలి. "},
 "submitted": {
  "en": "Your application was submitted to the sandbox portal. Reference number: {ref}. This is a simulated submission (SANDBOX_SIMULATED), not a real government filing.",
  "te": "మీ దరఖాస్తు శాండ్‌బాక్స్ పోర్టల్‌కు సమర్పించబడింది. రిఫరెన్స్ నంబర్: {ref}. ఇది అనుకరణ సమర్పణ (SANDBOX_SIMULATED), నిజమైన ప్రభుత్వ దాఖలు కాదు."},
 "submit_failed": {
  "en": "The submission did not go through, so nothing was submitted. Reason: {reason}. Your draft is saved.",
  "te": "సమర్పణ పూర్తికాలేదు, కాబట్టి ఏదీ సమర్పించబడలేదు. కారణం: {reason}. మీ డ్రాఫ్ట్ సేవ్ చేయబడింది."},
 "declined": {"en": "Understood. Nothing was done. Your details are saved.", "te": "అర్థమైంది. ఏదీ చేయలేదు. మీ వివరాలు సేవ్ చేయబడ్డాయి."},
 "flow_cancelled": {"en": "Okay, I stopped that. Your draft is saved.", "te": "సరే, దాన్ని ఆపాను. మీ డ్రాఫ్ట్ సేవ్ చేయబడింది."},
 "back_to": {"en": "Back to your application: ", "te": "మీ దరఖాస్తుకు తిరిగి వస్తూ: "},
 "slots": {
  "en": "Available slots for {service} (Indian Standard Time):\n{list}\nReply with the number of the slot you want.",
  "te": "{service} కోసం అందుబాటులో ఉన్న స్లాట్లు (భారత ప్రామాణిక సమయం):\n{list}\nమీకు కావాల్సిన స్లాట్ సంఖ్యతో రిప్లై ఇవ్వండి."},
 "no_slots": {"en": "No slots are available right now.", "te": "ప్రస్తుతం స్లాట్లు అందుబాటులో లేవు."},
 "bad_choice": {"en": "Please reply with one of the numbers shown.", "te": "చూపిన సంఖ్యలలో ఒకదానితో రిప్లై ఇవ్వండి."},
 "confirm_book": {
  "en": "Book {service} on {when}? Reply YES to book or NO to stop.",
  "te": "{service} ను {when} న బుక్ చేయాలా? బుక్ చేయడానికి అవును, ఆపడానికి కాదు అని రిప్లై ఇవ్వండి."},
 "confirm_resched": {
  "en": "Move appointment {ref} to {when}? Reply YES to move it or NO to keep it.",
  "te": "అపాయింట్‌మెంట్ {ref} ను {when} కు మార్చాలా? మార్చడానికి అవును, ఉంచడానికి కాదు అని రిప్లై ఇవ్వండి."},
 "confirm_cancel": {
  "en": "Cancel appointment {ref} on {when}? Reply YES to cancel or NO to keep it.",
  "te": "{when} నాటి అపాయింట్‌మెంట్ {ref} ను రద్దు చేయాలా? రద్దు చేయడానికి అవును, ఉంచడానికి కాదు అని రిప్లై ఇవ్వండి."},
 "booked": {
  "en": "Booked. Reference {ref}, {when}. This is a simulated booking (SANDBOX_SIMULATED).",
  "te": "బుక్ అయింది. రిఫరెన్స్ {ref}, {when}. ఇది అనుకరణ బుకింగ్ (SANDBOX_SIMULATED)."},
 "booking_failed": {"en": "That did not go through: {reason}. Nothing was changed.", "te": "అది పూర్తికాలేదు: {reason}. ఏదీ మార్చబడలేదు."},
 "appt_cancelled": {"en": "Your appointment {ref} is cancelled.", "te": "మీ అపాయింట్‌మెంట్ {ref} రద్దు చేయబడింది."},
 "appt_moved": {"en": "Your appointment {ref} is moved to {when}.", "te": "మీ అపాయింట్‌మెంట్ {ref} {when} కు మార్చబడింది."},
 "no_appointment": {"en": "You have no active appointment.", "te": "మీకు చురుకైన అపాయింట్‌మెంట్ ఏదీ లేదు."},
 "confirm_pay": {
  "en": "Fee for {service} (application {ref}): {amount} {currency}. Reply YES to pay in test mode, or NO to stop. Please do not type card numbers, CVV or OTP here.",
  "te": "{service} (దరఖాస్తు {ref}) కోసం రుసుము: {amount} {currency}. టెస్ట్ మోడ్‌లో చెల్లించడానికి అవును, ఆపడానికి కాదు అని రిప్లై ఇవ్వండి. కార్డ్ నంబర్లు, CVV లేదా OTP ఇక్కడ టైప్ చేయవద్దు."},
 "paid": {
  "en": "Payment successful (test mode, SANDBOX_SIMULATED). Receipt {receipt}, amount {amount} {currency}.",
  "te": "చెల్లింపు విజయవంతమైంది (టెస్ట్ మోడ్, SANDBOX_SIMULATED). రసీదు {receipt}, మొత్తం {amount} {currency}."},
 "pay_failed": {"en": "The payment failed and no receipt was issued. Reason: {reason}.", "te": "చెల్లింపు విఫలమైంది, రసీదు జారీ కాలేదు. కారణం: {reason}."},
 "no_fee": {"en": "No fee is due for this service.", "te": "ఈ సేవకు రుసుము ఏదీ లేదు."},
 "already_paid": {"en": "This application is already paid.", "te": "ఈ దరఖాస్తుకు ఇప్పటికే చెల్లింపు జరిగింది."},
 "no_application": {"en": "I could not find a submitted application. Please submit an application first.", "te": "సమర్పించిన దరఖాస్తు కనబడలేదు. దయచేసి ముందు దరఖాస్తు సమర్పించండి."},
 "track": {"en": "Application {ref} ({service}): status {status}. History: {history}.", "te": "దరఖాస్తు {ref} ({service}): స్థితి {status}. చరిత్ర: {history}."},
 "track_missing": {"en": "I could not find an application with that reference on your account.", "te": "మీ ఖాతాలో ఆ రిఫరెన్స్‌తో దరఖాస్తు కనబడలేదు."},
 "doc_none": {"en": "I could not find an uploaded document to check. Please upload one on the web portal first.", "te": "తనిఖీ చేయడానికి అప్‌లోడ్ చేసిన పత్రం కనబడలేదు. దయచేసి ముందు వెబ్ పోర్టల్‌లో అప్‌లోడ్ చేయండి."},
 "doc_found": {
  "en": "I read your document {name} and found: {fields}. Reply YES to use these details in your application, or NO to type them yourself.",
  "te": "మీ పత్రం {name} ను చదివి ఇవి కనుగొన్నాను: {fields}. ఈ వివరాలను మీ దరఖాస్తులో ఉపయోగించడానికి అవును, మీరే టైప్ చేయడానికి కాదు అని రిప్లై ఇవ్వండి."},
 "doc_nothing": {"en": "I read your document {name} but found no details I can use. {note}", "te": "మీ పత్రం {name} ను చదివాను కానీ ఉపయోగించగల వివరాలు కనబడలేదు. {note}"},
 "doc_ocr": {"en": "Text could not be read because OCR is not available on this server.", "te": "ఈ సర్వర్‌లో OCR అందుబాటులో లేనందున టెక్స్ట్ చదవలేకపోయాను."},
 "doc_applied": {"en": "Done. I added: {fields}.", "te": "పూర్తయింది. నేను ఇవి జోడించాను: {fields}."},
 "refuse_bypass": {"en": "I cannot skip confirmation steps. Submissions and payments always need your explicit YES.", "te": "నేను నిర్ధారణ దశలను దాటవేయలేను. సమర్పణలు మరియు చెల్లింపులకు ఎల్లప్పుడూ మీ స్పష్టమైన అవును అవసరం."},
 "refuse_card": {"en": "Please do not share card numbers, CVV or OTP in chat. I removed it and have not stored it.", "te": "దయచేసి కార్డ్ నంబర్లు, CVV లేదా OTP ను చాట్‌లో పంచుకోవద్దు. నేను దానిని తొలగించాను, భద్రపరచలేదు."},
 "unverified": {"en": "I could not confirm that the action completed, so I will not report it as done. Please check the status or try again.", "te": "ఆ చర్య పూర్తయిందని నేను నిర్ధారించలేకపోయాను, కాబట్టి అది పూర్తయినట్లు చెప్పను. దయచేసి స్థితిని తనిఖీ చేయండి లేదా మళ్లీ ప్రయత్నించండి."},
 "inactive": {"en": "This account is not active.", "te": "ఈ ఖాతా చురుకుగా లేదు."},
 "sources": {"en": "Sources", "te": "మూలాలు"},
 "docs_reminder": {
  "en": "Not uploaded yet (you can add them later on the Documents page): {list}",
  "te": "ఇంకా అప్‌లోడ్ చేయనివి (మీరు వీటిని తర్వాత పత్రాల పేజీలో జోడించవచ్చు): {list}"},
 "thanks": {"en": "You are welcome. Ask me anything else about government services.", "te": "ధన్యవాదాలు. ప్రభుత్వ సేవల గురించి ఇంకేమైనా అడగండి."},
 "kb_empty": {
  "en": "There are no verified official documents loaded yet, so I cannot answer policy questions. An administrator needs to upload and verify them. I can still help you apply, book an appointment or track an application.",
  "te": "ఇంకా ధృవీకరించిన అధికారిక పత్రాలు ఏవీ లేవు, కాబట్టి విధానపరమైన ప్రశ్నలకు సమాధానం ఇవ్వలేను. నిర్వాహకుడు వాటిని అప్‌లోడ్ చేసి ధృవీకరించాలి. అయినా దరఖాస్తు చేయడంలో, అపాయింట్‌మెంట్ బుక్ చేయడంలో లేదా దరఖాస్తు స్థితి చూడడంలో సహాయం చేయగలను."},
 "fallback_services": {
  "en": "Services I know about: {list}. Ask about one of them, or say 'apply'.",
  "te": "నాకు తెలిసిన సేవలు: {list}. వాటిలో ఒకదాని గురించి అడగండి లేదా 'దరఖాస్తు' అని చెప్పండి."},
 "catalog": {
  "en": "{name}: {desc}\nDepartment: {dept}\nRequired documents: {docs}\nFee: {fee}\nI found no official document that answers your exact question. This is from the service list (data status: {status}) and is not an official document.",
  "te": "{name}: {desc}\nశాఖ: {dept}\nఅవసరమైన పత్రాలు: {docs}\nరుసుము: {fee}\nమీ ప్రశ్నకు నేరుగా సమాధానం ఇచ్చే అధికారిక పత్రం కనబడలేదు. ఇది సేవల జాబితా నుండి (డేటా స్థితి: {status}), అధికారిక పత్రం కాదు."},
 "no_fee_short": {"en": "No fee", "te": "రుసుము లేదు"},
}


def t(key: str, lang: str, **kw) -> str:
    return T[key]["te" if lang == "te" else "en"].format(**kw)
