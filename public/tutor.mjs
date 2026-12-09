import concepts from '/concepts.mjs';

const words = {
  ru: {brand:'ИИ-репетитор', title:'Разбери ход решения', input:'Задача', sample:'Загрузить пример', subject:'Предмет',
    math:'Математика', physics:'Физика', chemistry:'Химия', informatics:'Информатика', language:'Язык задачи',
    task:'Условие', student:'Ответ ученика', correct:'Эталон для проверки', reference:'Эталон вводит преподаватель. В разборе он скрыт.',
    submit:'Разобрать с ИИ', quick:'Быстрая подсказка', privacy:'Задачи обрабатываются в браузере. При первом запуске загружается около 812 МБ.',
    output:'Разбор репетитора', diagnosis:'Что проверить', steps:'Подсказки', question:'Самопроверка',
    idle:'Введи задачу и ответ ученика или загрузи пример.', loading:'Загружаю Qwen3.5…', generating:'Репетитор разбирает задачу…',
    done:'Разбор готов.', required:'Заполни все поля.',
    engine:'Источник · Qwen3.5 на твоём устройстве', rule:'Источник · Предметное правило',
    generic:'Источник · Общая подсказка', modelError:'Модель не загрузилась. Доступна подсказка ниже, с ИИ можно попробовать снова.',
    rejected:'Модель не прошла проверку ответа. Показана запасная подсказка.',
    correctPrefix:'Ответ верный. ', fallbackDiagnosis:'Сверь решение с условием задачи.',
    fallbackSteps:['Выдели известные величины и то, что нужно найти.', 'Выбери правило и проверь, применимо ли оно к условию.'],
    fallbackQuestion:'Как проверить, что результат согласуется с условием?'},
  kk: {brand:'ЖИ-репетитор', title:'Шешу жолын талда', input:'Есеп', sample:'Мысалды жүктеу', subject:'Пән',
    math:'Математика', physics:'Физика', chemistry:'Химия', informatics:'Информатика', language:'Есептің тілі',
    task:'Есептің шарты', student:'Оқушының жауабы', correct:'Тексеруге арналған жауап', reference:'Дұрыс жауапты мұғалім енгізеді. Талдауда ол жасырын қалады.',
    submit:'ЖИ көмегімен талдау', quick:'Жедел кеңес', privacy:'Есеп браузерде өңделеді. Алғашқы іске қосқанда шамамен 812 МБ жүктеледі.',
    output:'Репетитордың талдауы', diagnosis:'Нені тексеру керек?', steps:'Кеңестер', question:'Өзіндік тексеру',
    idle:'Есеп пен оқушының жауабын енгіз немесе мысалды жүкте.', loading:'Qwen3.5 моделі жүктеліп жатыр…', generating:'Репетитор есепті талдап жатыр…',
    done:'Талдау дайын.', required:'Барлық өрісті толтыр.',
    engine:'Дереккөз · Құрылғыңдағы Qwen3.5', rule:'Дереккөз · Пән ережесі', generic:'Дереккөз · Жалпы кеңес',
    modelError:'Модель жүктелмеді. Төмендегі кеңесті пайдалана аласың немесе қайта көр.',
    rejected:'Модельдің жауабы тексерістен өтпеді. Қосымша кеңес көрсетілді.',
    correctPrefix:'Жауабың дұрыс. ', fallbackDiagnosis:'Шешу жолыңды есептің шартымен салыстыр.',
    fallbackSteps:['Берілген шамаларды және ізделетін шаманы бөлек жаз.', 'Тиісті ережені таңдап, осы есепке қолданылатынын тексер.'],
    fallbackQuestion:'Нәтиженің шартқа сай екенін қалай тексересің?'}
};

const examples = {
  ru: {task:'Резисторы на 6 и 12 Ом соединены параллельно. К этому участку последовательно подключён резистор на 5 Ом. Найди общее сопротивление.', student_answer:'23 Ом', correct_answer:'9 Ом'},
  kk: {task:'Кедергілері 8 және 24 Ом болатын резисторлар параллель жалғанған. Осы бөлікке 4 Ом резистор тізбектей жалғанды. Жалпы кедергіні тап.', student_answer:'36 Ом', correct_answer:'10 Ом'}
};

const system = "Ты — ИИ-репетитор. Не называй верный ответ. Ответь только JSON с полями diagnosis, hint_steps (2–4 шага), check_question на языке записи (ru — по-русски, kk — по-казахски).\nПиши каждое предложение на языке задания. Для kk все три значения пиши полностью по-казахски. Свяжи расхождение с конкретным правилом, предложи два или три коротких действия и один вопрос для самопроверки. Если ученик прав, подтверди верность и объясни принцип. Не повторяй результат ни цифрами, ни словами, ни в других единицах, ни готовым выражением. Вместо подстановки чисел называй величины словами.";
const answerSchema = {
  type:'object',
  properties:{
    diagnosis:{type:'string'},
    hint_steps:{type:'array',items:{type:'string'},minItems:2,maxItems:4},
    check_question:{type:'string'}
  },
  required:['diagnosis','hint_steps','check_question'],
  additionalProperties:false
};

function modelRequest(row) {
  return 'Язык: ' + row.language + '\nПредмет: ' + row.subject + '\nЗадача: ' + row.task +
    '\nВерный ответ: ' + row.correct_answer + '\nОтвет ученика: ' + row.student_answer;
}

const qs = selector => document.querySelector(selector);
const form = qs('#problem');
const result = qs('#result');
const buttons = ['#submit', '#quick', '#sample'].map(qs);
let locale = 'ru';
let state = 'idle';
let downloadPercent = null;
let answerSource = null;
let enginePromise = null;

function showState(next) {
  state = next;
  const label = words[locale][next];
  qs('#status').textContent = next === 'loading' && downloadPercent !== null ? label + ' ' + downloadPercent + '%' : label;
  qs('#status').toggleAttribute('data-error', next === 'required' || next === 'modelError');
  qs('#status').hidden = next === 'done';
}

function payloadFromForm() {
  const payload = Object.fromEntries([...new FormData(form)].map(([key, value]) => [key, value.trim()]));
  if (Object.values(payload).some(value => !value)) {
    showState('required');
    return null;
  }
  return payload;
}

function normalized(text) {
  return text.normalize('NFKC').toLowerCase().replace(/\s+/g, ' ').replaceAll('−','-').replaceAll(',','.').trim();
}

function containsReference(text, reference) {
  const value = normalized(reference);
  if (value.length < 2) return false;
  const escaped = value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  return new RegExp('(?:^|[^\\p{L}\\p{N}])' + escaped + '(?:$|[^\\p{L}\\p{N}])','u').test(normalized(text));
}

function safeFallback(payload) {
  const language = words[payload.language];
  const task = normalized(payload.task);
  const match = concepts.find(card => card.subject === payload.subject && new RegExp(card.cue, 'su').test(task) &&
    ![card[payload.language].diagnosis, ...card[payload.language].steps, card[payload.language].question].some(line => containsReference(line, payload.correct_answer)));
  const card = match?.[payload.language];
  const prefix = normalized(payload.student_answer) === normalized(payload.correct_answer) ? language.correctPrefix : '';
  return {
    source: card ? 'rule' : 'generic',
    answer: {
      diagnosis: prefix + (card?.diagnosis ?? language.fallbackDiagnosis),
      hint_steps: card?.steps ?? language.fallbackSteps,
      check_question: card?.question ?? language.fallbackQuestion
    }
  };
}

function safeModelAnswer(raw, payload) {
  const start = raw.indexOf('{'), end = raw.lastIndexOf('}');
  if (start < 0 || end <= start) return null;
  let answer;
  try { answer = JSON.parse(raw.slice(start, end + 1)); } catch { return null; }
  if (!Array.isArray(answer.hint_steps) || answer.hint_steps.length < 2 || answer.hint_steps.length > 4) return null;
  const parts = [answer.diagnosis, ...answer.hint_steps, answer.check_question];
  if (parts.some(part => typeof part !== 'string' || !part.trim() || /[\p{N}=]/u.test(part) || containsReference(part, payload.correct_answer))) return null;
  if (!answer.check_question.trim().endsWith('?')) return null;
  const kazakh = /[әғқңөұүһі]/iu;
  if (payload.language === 'kk' && !parts.every(part => kazakh.test(part))) return null;
  if (payload.language === 'ru' && parts.some(part => kazakh.test(part))) return null;
  return answer;
}

function render(item, lang, message = 'done') {
  const {answer, source} = item;
  answerSource = source;
  qs('#source').textContent = words[locale][source];
  qs('#diagnosis').textContent = answer.diagnosis;
  qs('#question').textContent = answer.check_question;
  qs('#steps').replaceChildren(...answer.hint_steps.map(step => {
    const li = document.createElement('li');
    li.textContent = step;
    return li;
  }));
  result.lang = lang;
  result.hidden = false;
  showState(message);
}

const MODEL_BYTES = 811841152;

function modelProgress(loaded, total) {
  if (total > 0) {
    downloadPercent = Math.min(100, Math.round(100 * loaded / total));
    showState('loading');
  }
}

async function loadWithoutCache(url) {
  const chunks = [];
  const partSize = 16 * 1024 * 1024;
  for (let start = 0; start < MODEL_BYTES; start += partSize) {
    const end = Math.min(MODEL_BYTES - 1, start + partSize - 1);
    const response = await fetch(url, {headers:{Range:'bytes=' + start + '-' + end},cache:'no-store'});
    if (response.status !== 206 || response.headers.get('content-range') !== 'bytes ' + start + '-' + end + '/' + MODEL_BYTES) {
      await response.body?.cancel();
      throw new Error('Incomplete model transfer');
    }
    const data = await response.arrayBuffer();
    if (data.byteLength !== end + 1 - start) throw new Error('Incomplete model chunk');
    chunks.push(data);
    modelProgress(end + 1, MODEL_BYTES);
  }
  return new File(chunks, 'model.gguf', {type:'application/octet-stream'});
}

async function getEngine() {
  if (!enginePromise) {
    showState('loading');
    downloadPercent = null;
    enginePromise = (async () => {
      const { Wllama, LoggerWithoutDebug } = await import('/engine.mjs');
      const url = path => new URL(path, location.href).href;
      const engine = new Wllama({default:url('/engine.wasm')},{logger:LoggerWithoutDebug,allowOffline:true});
      engine.setCompat({wasm:url('/compat.wasm')});
      const config = {n_ctx: 1536, n_threads: Math.min(4, navigator.hardwareConcurrency || 1), n_gpu_layers: 0};
      const modelUrl = url('/model.gguf');
      const storage = await navigator.storage?.estimate().catch(() => null);
      let loaded = false;
      if (storage && storage.quota - storage.usage >= MODEL_BYTES * 1.15) {
        try {
          await engine.loadModelFromUrl(modelUrl, {...config, progressCallback:({loaded,total}) => modelProgress(loaded,total)});
          loaded = true;
        } catch (error) {
          if (error.name !== 'QuotaExceededError') throw error;
        }
      }
      if (!loaded) {
        const model = await loadWithoutCache(modelUrl);
        await engine.loadModel([model], config);
      }
      return engine;
    })().catch(error => {
      enginePromise = null;
      throw error;
    });
  }
  return enginePromise;
}

document.querySelectorAll('[data-lang]').forEach(button => button.addEventListener('click', () => {
  locale = button.dataset.lang;
  document.documentElement.lang = locale;
  document.querySelectorAll('[data-lang]').forEach(item => item.setAttribute('aria-pressed', String(item === button)));
  document.querySelectorAll('[data-text]').forEach(item => { item.textContent = words[locale][item.dataset.text]; });
  if (!form.elements.task.value) form.elements.language.value = locale;
  if (answerSource) qs('#source').textContent = words[locale][answerSource];
  showState(state);
}));

qs('#sample').addEventListener('click', () => {
  form.elements.language.value = locale;
  form.elements.subject.value = 'physics';
  for (const [key,value] of Object.entries(examples[locale])) form.elements.namedItem(key).value = value;
  result.hidden = true;
  showState('idle');
  form.elements.task.focus();
});

qs('#quick').addEventListener('click', () => {
  const payload = payloadFromForm();
  if (payload) render(safeFallback(payload), payload.language);
});

form.addEventListener('submit', async event => {
  event.preventDefault();
  if (buttons[0].disabled) return;
  const payload = payloadFromForm();
  if (!payload) return;
  qs('#submit').disabled = true;
  qs('#sample').disabled = true;
  result.hidden = true;
  form.setAttribute('aria-busy', 'true');
  try {
    const engine = await getEngine();
    showState('generating');
    const response = await engine.createChatCompletion({
      messages: [{role:'system',content:system}, {role:'user',content:modelRequest(payload)}],
      temperature:0, max_tokens:256, chat_template_kwargs:{enable_thinking:false},
      response_format:{type:'json_schema',json_schema:{name:'tutor_answer',schema:answerSchema,strict:true}}
    });
    const answer = safeModelAnswer(response.choices[0].message.content ?? '', payload);
    render(answer ? {answer,source:'engine'} : safeFallback(payload), payload.language, answer ? 'done' : 'rejected');
  } catch (error) {
    console.warn('Local model unavailable', error?.name);
    render(safeFallback(payload), payload.language, 'modelError');
  } finally {
    buttons.forEach(button => { button.disabled = false; });
    form.removeAttribute('aria-busy');
  }
});
showState('idle');
