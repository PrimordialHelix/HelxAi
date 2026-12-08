#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <math.h>

static double emotion_similarity(const char *current_emotion, const char *entry_emotion) {
    int current_neutral = (!current_emotion || strcmp(current_emotion, "neutral") == 0);
    int entry_neutral = (!entry_emotion || strcmp(entry_emotion, "neutral") == 0);

    if (current_neutral) {
        return entry_neutral ? 0.5 : 1.0;
    }
    if (strcmp(current_emotion, entry_emotion) == 0) {
        return 5.0;
    }
    if (
        (strcmp(current_emotion, "sad") == 0 || strcmp(current_emotion, "lonely") == 0) &&
        (strcmp(entry_emotion, "sad") == 0 || strcmp(entry_emotion, "lonely") == 0)
    ) {
        return 4.0;
    }
    if (
        (strcmp(current_emotion, "stressed") == 0 || strcmp(current_emotion, "anxious") == 0 || strcmp(current_emotion, "angry") == 0) &&
        (strcmp(entry_emotion, "stressed") == 0 || strcmp(entry_emotion, "anxious") == 0 || strcmp(entry_emotion, "angry") == 0)
    ) {
        return 2.5;
    }
    return 0.5;
}

static PyObject *score_memory_entry_fast(PyObject *self, PyObject *args, PyObject *kwargs) {
    PyObject *query_keywords;
    PyObject *entry_keywords;
    const char *emotion;
    const char *entry_emotion;
    double age_hours;
    int importance;
    int is_summary;
    static char *kwlist[] = {
        "query_keywords",
        "entry_keywords",
        "emotion",
        "entry_emotion",
        "age_hours",
        "importance",
        "is_summary",
        NULL
    };

    if (!PyArg_ParseTupleAndKeywords(
        args,
        kwargs,
        "OOssdip",
        kwlist,
        &query_keywords,
        &entry_keywords,
        &emotion,
        &entry_emotion,
        &age_hours,
        &importance,
        &is_summary
    )) {
        return NULL;
    }

    PyObject *query_set = PySet_New(query_keywords);
    PyObject *entry_iter = PyObject_GetIter(entry_keywords);
    if (!query_set || !entry_iter) {
        Py_XDECREF(query_set);
        Py_XDECREF(entry_iter);
        return NULL;
    }

    PyObject *item;
    int keyword_overlap = 0;
    while ((item = PyIter_Next(entry_iter))) {
        int contains = PySet_Contains(query_set, item);
        Py_DECREF(item);
        if (contains < 0) {
            Py_DECREF(query_set);
            Py_DECREF(entry_iter);
            return NULL;
        }
        if (contains) {
            keyword_overlap += 1;
        }
    }

    Py_DECREF(query_set);
    Py_DECREF(entry_iter);

    double emotion_score = emotion_similarity(emotion, entry_emotion) * 5.0;
    double keyword_score = keyword_overlap * 2.5;
    double recency_score = fmax(0.0, 12.0 - log1p(age_hours > 0.0 ? age_hours : 0.0));
    double decay_multiplier = fmax(0.2, 1.0 - fmin(age_hours / (24.0 * 14.0), 0.8));
    double importance_score = importance * 3.5;
    double summary_bonus = is_summary ? 1.5 : 0.0;
    double emotional_priority_bonus = strcmp(entry_emotion, "neutral") == 0 ? 0.0 : 2.0;
    double score = (emotion_score + keyword_score + recency_score + importance_score + summary_bonus + emotional_priority_bonus) * decay_multiplier;

    return Py_BuildValue("did", score, keyword_overlap, recency_score);
}

static PyObject *score_governor_candidate_fast(PyObject *self, PyObject *args, PyObject *kwargs) {
    int is_primary;
    int is_secondary;
    int word_count;
    int correctness;
    int emotional_leakage;
    int generic_reply;
    int repetition;
    static char *kwlist[] = {
        "is_primary",
        "is_secondary",
        "word_count",
        "correctness",
        "emotional_leakage",
        "generic_reply",
        "repetition",
        NULL
    };

    if (!PyArg_ParseTupleAndKeywords(
        args,
        kwargs,
        "ppiiipp",
        kwlist,
        &is_primary,
        &is_secondary,
        &word_count,
        &correctness,
        &emotional_leakage,
        &generic_reply,
        &repetition
    )) {
        return NULL;
    }

    int relevance = is_primary ? 40 : (is_secondary ? 28 : 8);
    int clarity = (word_count >= 8 && word_count <= 120) ? 20 : 10;
    int penalty_total = 0;
    if (emotional_leakage) {
        penalty_total += 50;
    }
    if (generic_reply) {
        penalty_total += 30;
    }
    if (repetition) {
        penalty_total += 20;
    }

    int base_score = relevance + clarity + correctness;
    int score = base_score - penalty_total;
    if (score < 0) {
        score = 0;
    }

    return Py_BuildValue("iiii", score, base_score, penalty_total, clarity);
}

static PyMethodDef AcceleratorMethods[] = {
    {"score_memory_entry_fast", (PyCFunction)score_memory_entry_fast, METH_VARARGS | METH_KEYWORDS, "Fast memory scoring in C."},
    {"score_governor_candidate_fast", (PyCFunction)score_governor_candidate_fast, METH_VARARGS | METH_KEYWORDS, "Fast governor scoring in C."},
    {NULL, NULL, 0, NULL}
};

static struct PyModuleDef accelerator_module = {
    PyModuleDef_HEAD_INIT,
    "_accelerator_c",
    "HELX performance accelerator C module.",
    -1,
    AcceleratorMethods
};

PyMODINIT_FUNC PyInit__accelerator_c(void) {
    return PyModule_Create(&accelerator_module);
}
