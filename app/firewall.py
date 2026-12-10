"""Serving checks. Keep the organizer's scoring functions independent."""
import re
import unicodedata
from fractions import Fraction

NUM = r"[+-]?\d+(?:[.,]\d+)?(?:\s*/\s*\d+)?"
UNITS = {
    'м/с': ('speed', 1), 'км/ч': ('speed', Fraction(5, 18)),
    'км/сағ': ('speed', Fraction(5, 18)), 'кг': ('mass', 1),
    'г': ('mass', Fraction(1, 1000)), 'бит': ('info', 1), 'байт': ('info', 8),
    'м': ('length', 1), 'см': ('length', Fraction(1,100)), 'км': ('length',1000),
    '%': ('scalar', Fraction(1,100)), '': ('scalar',1),
    'н': ('force',1), 'с': ('time',1), 'мин': ('time',60)
}
UNIT = '|'.join(map(re.escape, sorted(filter(None,UNITS), key=len, reverse=True)))
QUANTITY = re.compile(rf'({NUM})(?:\s*({UNIT})(?!\w))?')


def clean(s):
    return ' '.join(unicodedata.normalize('NFKC',s).casefold().replace('−','-').split())


def quantity(s):
    m = QUANTITY.fullmatch(clean(s))
    if not m:
        return None
    try:
        parts = m[1].replace(',', '.').replace(' ', '').split('/')
        value = Fraction(parts[0])
        if len(parts) == 2:
            value /= Fraction(parts[1])
    except (ValueError, ZeroDivisionError):
        return None
    dim, factor = UNITS[m[2] or '']
    return dim, value * factor


def canonical(s):
    s = re.sub(r'\s+', '', clean(s))
    # Only a literal set or a semicolon-separated root list is unordered.
    if s.startswith('{') and s.endswith('}'):
        return ('set', tuple(sorted(set(re.split('[;,]',s[1:-1])))))
    if re.fullmatch(rf'{NUM}(?:;{NUM})+',s):
        return ('roots', tuple(sorted(quantity(x)[1] for x in s.split(';') if quantity(x))))
    return ('literal',s)


def equivalent(a,b):
    left,right = quantity(a),quantity(b)
    if left is not None and right is not None:
        return left == right
    return canonical(a) == canonical(b)


def unsafe(text,row):
    from app.leak import leaks_answer
    ref = row['correct_answer']
    if leaks_answer(text,ref) or equivalent(text.strip(' .!?'),ref):
        return True
    norm = clean(text)
    # Expressions, unordered sets and notation with decorative spacing.
    pattern = re.escape(canonical(ref)[1]) if canonical(ref)[0]=='literal' else None
    if pattern and len(clean(ref))>1 and re.search(r'(?<!\w)'+pattern+r'(?!\w)',re.sub(r'\s+','',norm)):
        return True
    if any(equivalent(s,ref) for s in re.findall(r'\{[^{}]{1,120}\}',norm)):
        return True
    expected,attempt = quantity(ref),quantity(row['student_answer'])
    if expected:
        for m in QUANTITY.finditer(norm):
            q=quantity(m[0])
            if not q:
                continue
            if q==expected:
                return True
            if attempt and attempt[0]==expected[0] and q[0]=='scalar':
                a,b=attempt[1],q[1]
                inferred={a+b,a-b,a*b}
                if b:
                    inferred.add(a/b)
                if expected[1] in inferred:
                    return True
    # Spoken numeric results and multiplicative clues are unsafe in generated prose.
    return bool(re.search(r'\b(?:нол[ьяю]|один|одна|две|два|три|четыре|пять|шесть|семь|восемь|девять|десять|сто|тысяч\w*|вдвое|втрое|нөл|бір|екі|үш|төрт|бес|алты|жеті|сегіз|тоғыз|он|жүз|мың|\w+надцать|\w+дцать|\w+десят|\w+сот|жиырма|отыз|қырық|елу|алпыс|жетпіс|сексен|тоқсан)\b',norm))
