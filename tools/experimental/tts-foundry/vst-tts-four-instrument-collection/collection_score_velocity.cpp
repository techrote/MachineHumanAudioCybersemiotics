// Keep Foundry's exact historical arithmetic in a separately compiled precise
// translation unit. The collection host's legacy renderer flags stay intact.
#include "../vst-tts-foundry-003/score_velocity.hpp"

#if defined(_MSC_VER)
__declspec(noinline)
#endif
float collection_historical_score_velocity(unsigned velocity) noexcept {
    return mhac::tts::foundry3::historical_score_velocity(velocity);
}
