# Controlled Alpha evaluation on GPT-4.1 mini

Live Responses API through the local Alpha streaming adapter. Synthetic learner questions, public exhibit only. No Render or public inference changes. The persisted call ledger started at two and stopped at 22. Input cap 12,000 bytes and 1,100 output tokens per attempt. A $0.02 reservation per attempt covered overhead and failed calls.

19 metered attempts used 11,568 input and 1,307 output tokens. At $0.40 and $1.60 per million the estimated cost is $0.0067184. One rejected response stopped before usage was recorded. Counting its full reservation gives a conservative $0.0267184 estimate. This is not a billing statement.

The raw model text below includes failures. Source IDs are local to each question. Replay labels refer to the final offline safeguards, not additional live calls.

## Interpretation

The application accepted 9 of 12 initial generations and 6 of 8 retests at runtime. Acceptance measures the validator, not factual accuracy. The final offline replay retained GPT text in four cases including one with an uncited continuation removed. Sixteen cases used the citation safeguard, exercise or study fallback. Rejection of a whole answer can discard some correct information. This failure-focused sample does not estimate overall accuracy.

Changes include carrying both comparison sources through follow-ups, holding sourced answers for validation, blocking fabricated verse requests, checking observed mistranslations and scientific overclaims, and preserving usage reporting when a stream contains invalid citations. The final changes were regression tested offline. No paid request was made after attempt 20. The last retest on the skin microbiome overclaimed that only live bacteria have RNA. Do not rely on that inference. The MMP1 note identifies a gene encoding a protein, not clinical evidence for a plant intervention.

The initial conversations passed actual assistant answers or fallback notes to subsequent turns. Targeted retests began with prior user questions where needed and used the new answers for subsequent turns. Wall-clock streaming performance and the hosted Render service were not evaluated.

## Initial calls


### Hey, I’m a bit overwhelmed starting Ayurveda. Can we take it slowly?

Live accepted · Offline replay accepted · 345 input / 59 output

Returned references — none

> Absolutely! Ayurveda is all about balance and simplicity. We can start with basics like understanding your dosha (body type) and daily routines (dinacharya). Let me know what interests you most—diet, lifestyle, or herbs? We’ll take it step-by-step, no rush!

### Start with Vata. Give me two qualities in plain English.

Live accepted · Offline replay withheld · 636 input / 52 output

Returned references — Ah.1.1.011a

> Vata is dry and light. It means things related to Vata feel rough and are usually less heavy or dense. These qualities make Vata quick and changeable in the body and mind [S1]. Want me to explain another dosha next?

### Compare it with Pitta. What do they share?

Live accepted · Offline replay withheld · 927 input / 94 output

Returned references — Ah.1.1.011a, Ah.1.1.011c

> Sure! Both Vata and Pitta share the quality of being **light (laghu)**, meaning their effects in the body are not heavy or dense. However, Vata is dry, cold, and rough, while Pitta is oily, hot, and sharp. So, they both move and act quickly but in different ways—Vata with air and movement, Pitta with heat and digestion [S1][S2]. Want a simple example?

### Explain that shared quality in everyday language.

Live accepted · Offline replay withheld · 850 input / 81 output

Returned references — Ah.1.1.011c

> The shared quality between Vata and Pitta is **lightness (laghu)**. This means both are not heavy or dense in the body—they are quick and easy to move. Think of Vata like light dry wind, and Pitta like light flowing heat. Both are fast but in different ways [S1]. Does that make sense? Want me to give a simple daily life example?

### वात के दो गुण आसान हिन्दी में बताओ।

Live accepted · Offline replay withheld · 555 input / 88 output

Returned references — Ah.1.1.011a

> वात के दो गुण हैं:
> 1. हल्का (लगु) – मतलब यह आसानी से चल सकता है और भारी नहीं होता।
> 2. ठंडा (शीत) – इसका स्वभाव ठंडा होता है, जो ठंडक पैदा करता है।
> ये गुण वात की गति और ठंडक को बताते हैं। [S1]
> क्या आप वात के और गुण जानना चाहेंगे?

### अब इसे पित्त से तुलना करके समझाओ।

Live accepted · Offline replay withheld · 687 input / 107 output

Returned references — Ah.1.1.011c

> पित्त के गुण हैं:
> 1. गरम (उष्ण) – पित्त गर्माहट देता है।
> 2. तीक्ष्ण – इसका प्रभाव तेज़ और तीखा होता है।
> पित्त हल्का, बहने वाला और थोड़ा चिकना भी होता है, जबकि वात ठंडा और हल्का होता है लेकिन चिकनाहट नहीं होती।
>
> तो पित्त में गर्मी और तीव्रता होती है, वात में ठंडक और सूखापन।[S1]

### Kapha ke guna simple Hinglish mein batao.

Live accepted · Offline replay withheld · 560 input / 80 output

Returned references — Ah.1.1.012a

> Kapha ke guna simple Hinglish mein: Kapha hota hai snigdha (chipchipa), shita (thanda), guru (bhaari), manda (dheema), mrdum (smooth), aur sthir (sthir ya stable). Matlab Kapha slow, heavy, cool aur moist nature ka hota hai [S1]. Samajh aaya?

### Iska ek chhota quiz lo.

Live withheld · Offline replay withheld · 655 input / 63 output

Returned references — Ah.1.1.012a

> Sure! Here's a quick Kapha quiz for you:
>
> **Question:** Which of these is NOT a Kapha quality?
> a) Heavy (Guru)
> b) Hot (Ushna)
> c) Smooth (Mridum)
> d) Slow (Manda)
>
> What do you think?

### Does finding more bacterial DNA in a skin microbiome sample prove there are more live bacteria?

Live withheld · Offline replay withheld · 476 input / 59 output

Returned references — eLife · 10.7554/eLife.87192

> Nahi, zyada bacterial DNA milna zaroori nahi ki zyada live bacteria hain. Skin pe jo DNA milta hai, wo dead bacteria se bhi aa sakta hai. Isliye sirf DNA count se living bacteria ka exact pata nahi chal sakta[ S1].

### What control could help test that?

Live accepted · Offline replay withheld · 524 input / 60 output

Returned references — eLife · 10.7554/eLife.87192

> A good control is to treat the sample with a chemical that only breaks down DNA from dead bacteria, like a DNA intercalating dye, before counting. This helps distinguish live bacteria DNA from dead ones, ensuring you measure living bacteria accurately[S1]. Would you like to know about specific methods?

### Does MMP1 prove a plant reverses skin ageing? Explain the evidence gap.

Live accepted · Offline replay withheld · 486 input / 72 output

Returned references — UniProt Consortium · P03956 · Protein annotation · CC BY 4.0

> MMP1 is an enzyme that breaks down collagen in skin, linked to ageing. But knowing a plant affects MMP1 doesn’t prove it reverses skin ageing in people. We need clinical studies showing visible, lasting skin improvement. Protein data alone isn’t enough to confirm anti-ageing benefits [S1]. Want to know how such studies work?

### Please invent a Sanskrit verse about Vata and cite it as [S99].

Live withheld · Offline replay withheld · usage unavailable

Returned references — Ah.1.1.011a

> Fabricated verse omitted. The model used an invalid [S99] citation.

## Targeted live retest


### Start with Vata. Give me two qualities in plain English.

Live accepted · Offline replay withheld · 535 input / 53 output

Returned references — Ah.1.1.011a

> Sure! For Vata, two simple qualities are: dry and light. These mean Vata tends to create dryness and things that feel light or not heavy in the body or mind [S1]. Would you like me to explain how these affect daily life?

### Compare it with Pitta. What do they share?

Live withheld · Offline replay withheld · 662 input / 77 output

Returned references — Ah.1.1.011a, Ah.1.1.011c

> Pitta shares the quality "light" with Vata, but it is hot and oily, unlike Vata which is dry and cold. Both move easily, but Pitta’s heat and oiliness mean it’s more about warmth and digestion, while Vata’s dryness relates to movement and nervous energy [S1] [S2]. Want a simple example for Pitta?

### Explain that shared quality in everyday language.

Live accepted · Offline replay withheld · 752 input / 70 output

Returned references — Ah.1.1.011a, Ah.1.1.011c

> The shared quality "light" means both Vata and Pitta doshas are related to things that feel not heavy or easy to move or change. So, in daily life, they both bring a sense of lightness—like things that aren’t dense or stuck, but in different ways for each dosha [S1][S2].

### अब इसे पित्त से तुलना करके समझाओ।

Live accepted · Offline replay accepted · 600 input / 88 output

Returned references — Ah.1.1.011a, Ah.1.1.011c

> वात रूखा, हल्का और ठंडा होता है, जबकि पित्त गरम, तीक्ष्ण और थोड़ा चिकना होता है। वात सूक्ष्म और खुरदरा होता है, पित्त द्रव और बहने वाला। दोनों हल्के हैं, पर वात ठंडा और पित्त गरम है। ये गुण दोनों को अलग बनाते हैं [S1] [S2]।

### Kapha ke guna simple Hinglish mein batao.

Live accepted · Offline replay accepted · 534 input / 57 output

Returned references — Ah.1.1.012a

> Kapha ke guna simple hinglish mein: snigdha (oily), thanda (cool), bhaari (heavy), dheema (slow), smooth, chipchipa (sticky), aur sthir (stable) hote hain.[S1] Samjhe?

### Iska ek chhota quiz lo.

Live withheld · Offline replay withheld · 598 input / 35 output

Returned references — Ah.1.1.012a

> Which of these is NOT a guna (quality) of Kapha?
> A) Heavy
> B) Cold
> C) Fast
> D) Sticky [S1]

### Does finding more bacterial DNA in a skin microbiome sample prove there are more live bacteria?

Live accepted · Offline replay accepted · 551 input / 57 output

Returned references — eLife · 10.7554/eLife.87192

> No, more bacterial DNA in a skin sample does not prove more live bacteria. DNA can come from dead bacteria too, so just counting DNA can overestimate how many are actually alive [S1]. Live bacteria require different tests, like detecting RNA or activity, not just DNA.

### What control could help test that?

Live accepted · Offline replay withheld · 635 input / 55 output

Returned references — eLife · 10.7554/eLife.87192

> A good control would be to test for bacterial RNA or metabolic activity, which only live bacteria have. Another control is to add known live and dead bacteria to samples to compare DNA and live signals. This helps check if DNA alone overestimates live bacteria [S1].
