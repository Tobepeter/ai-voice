#include <whisper.h>
#include <ggml-backend.h>

// 用已安装的 whisper.cpp 动态库，避免每条样本重复加载模型
extern "C" void * bench_load(const char * path, bool gpu) {
    ggml_backend_load_all();
    auto params = whisper_context_default_params();
    params.use_gpu = gpu;
    params.flash_attn = true;
    return whisper_init_from_file_with_params(path, params);
}

extern "C" int bench_run(void * context, const float * samples, int count) {
    auto params = whisper_full_default_params(WHISPER_SAMPLING_BEAM_SEARCH);
    params.n_threads = 4;
    params.language = "auto";
    params.translate = false;
    params.no_context = true;
    params.no_timestamps = false;
    params.print_progress = false;
    params.print_realtime = false;
    params.print_timestamps = false;
    params.token_timestamps = false;
    params.beam_search.beam_size = 5;
    params.greedy.best_of = 5;
    params.temperature = 0;
    params.temperature_inc = 0;
    params.vad = false;
    return whisper_full(static_cast<whisper_context *>(context), params, samples, count);
}
