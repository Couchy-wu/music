#ifndef MUSICVIZ_SCENE_H
#define MUSICVIZ_SCENE_H

#include "audio_features.h"
#include "image.h"

#include <memory>

namespace mv {

class Scene {
public:
    explicit Scene(const AudioFeatures& features) : f(features) {}
    virtual ~Scene() = default;

    virtual void render(int frame, Image& out) = 0;
    virtual const char* name() const = 0;

protected:
    const AudioFeatures& f;

    float beat_pulse(float t) const { return f.beat_pulse(t); }
    void add_grain(Image& frame, int frame_index, float strength = 0.016f);
    void finish_fades(Image& frame, float t);
};

std::unique_ptr<Scene> create_scene(int scene_id, const AudioFeatures& f);
const char* scene_name(int scene_id);
int scene_from_name(const char* name);

}  // namespace mv

#endif
