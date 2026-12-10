"""Conservative checks for cardinal-number disclosures in generated RU/KK prose."""
import re
from decimal import Decimal, InvalidOperation
from functools import lru_cache


def _lexicon():
    result = {}
    for words in (
        'ноль один два три четыре пять шесть семь восемь девять',
        'нөл бір екі үш төрт бес алты жеті сегіз тоғыз',
    ):
        result.update({word: value for value, word in enumerate(words.split())})
    for value, word in enumerate('десять одиннадцать двенадцать тринадцать четырнадцать пятнадцать шестнадцать семнадцать восемнадцать девятнадцать'.split(), 10):
        result[word] = value
    for words in (
        'десять двадцать тридцать сорок пятьдесят шестьдесят семьдесят восемьдесят девяносто',
        'он жиырма отыз қырық елу алпыс жетпіс сексен тоқсан',
    ):
        result.update({word: 10 * n for n,word in enumerate(words.split(), 1)})
    result.update({word: 100*n for n,word in enumerate('сто двести триста четыреста пятьсот шестьсот семьсот восемьсот девятьсот'.split(),1)})
    result.update({'одна': 1, 'одно': 1, 'две': 2, 'нулю': 0, 'двум': 2, 'трём': 3,
                   'пяти': 5, 'шести': 6, 'семи': 7, 'восьми': 8, 'девяти': 9, 'десяти': 10})
    return result


VALUES = _lexicon()
SCALES = {'жүз':100,'мың':1000,'тысяча':1000,'тысячи':1000,'тысяч':1000}
TOKEN = re.compile(r'[^\W\d_]+|[^\w\s]', re.UNICODE)


@lru_cache(maxsize=1024)
def numeric_target(answer):
    m = re.fullmatch(r'\s*([+−-]?\d+(?:[.,]\d+)?)\s*(?:[%°]|[^\W\d_][\w/·²³]*)?\s*', answer)
    if m:
        try:
            return Decimal(m[1].replace('−','-').replace(',','.'))
        except InvalidOperation:
            pass
    return None


def states_result(text, answer):
    target = numeric_target(answer)
    if target is None:
        return False
    group = total = 0
    active = False
    sign = 1
    for token in [*TOKEN.findall(text.casefold()), '.']:
        if token in VALUES:
            group += VALUES[token]
            active = True
        elif token in SCALES:
            if SCALES[token] == 100:
                group = (group or 1)*100
            else:
                total += (group or 1)*1000
                group = 0
            active = True
        else:
            if active and sign*(total+group) == target:
                return True
            group = total = 0
            active = False
            sign = -1 if token == 'минус' else 1
    return False
