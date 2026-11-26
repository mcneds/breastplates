float breastplate_coordinate(int offset) {
    ivec2 pixel = ivec2(97 + offset, 0);
    ivec2 rg = ivec2(round(texelFetch(Sampler0, pixel, 0).rg * 255.0));
    return float(rg.x * 256 + rg.y) / 32768.0 - 0.5;
}

void breastplate_geometry(vec3 original, vec3 originalNormal, vec2 originalUv,
                          inout vec3 position, inout vec3 normal, inout vec2 uv) {
    if (textureSize(Sampler0, 0) != ivec2(128, 64)) return;

    ivec4 metadata = ivec4(round(texelFetch(Sampler0, ivec2(96, 0), 0) * 255.0));
    if (metadata.rgb != ivec3(39, 174, 93) || metadata.a < 254) return;

    // A vanilla armor cuboid writes six quads: down, up, west, north,
    // east and south. Identify the torso's north quad without consulting
    // other GPU lanes. The UV check distinguishes the torso from limbs.
    int vertex = gl_VertexIndex;
    int corner = (vertex - gl_BaseVertexARB) % 24 - 12;
    const vec2 frontUv[4] = vec2[4](
        vec2(28, 20), vec2(20, 20), vec2(20, 32), vec2(28, 32)
    );
    const vec2 facePixels = vec2(64, 32);
    if (corner < 0 || corner >= 4) return;
    if (any(greaterThanEqual(abs(originalUv * facePixels - frontUv[corner]), vec2(0.01)))) return;

    float orientation = 1.0;
    vec3 anchor;
    mat3 pose;
    if (abs(ProjMat[2][3]) >= 0.5) {
        // World vertices already carry the chest normal in the wearer's pose.
        // Use one frame for all four corners, irrespective of GPU batching.
        vec3 forward = normalize(originalNormal);
        vec3 referenceUp = abs(forward.y) > 0.999 ? vec3(0, 0, 1) : vec3(0, 1, 0);
        vec3 right = normalize(cross(referenceUp, forward));
        vec3 down = cross(right, forward);
        // The vanilla player renderer scales the armored model by 15/16.
        const float pixel = 15.0 / 256.0;
        pose = mat3(right * (10.0 * pixel), down * (14.0 * pixel), forward * (14.0 * pixel));
        vec2 positionInFace = (frontUv[corner] - vec2(20, 20)) / vec2(8, 12);
        anchor = original - pose * vec3(positionInFace, 0.0);
    } else {
        // The inventory projection reflects and rescales the preview. Its
        // screen-space pose comes from the actual four preview vertices.
        int first = vertex - corner;
        vec4 packed = vec4(original, float(vertex));
        vec3 corners[4];
        uint found = 0u;
        uvec4 activeLanes = subgroupBallot(true);

#define BREASTPLATE_LANE(N) \
        if (uint(N) < gl_SubgroupSize && subgroupBallotBitExtract(activeLanes, uint(N))) { \
            vec4 point = subgroupBroadcast(packed, uint(N)); \
            int index = int(point.w) - first; \
            if (index >= 0 && index < 4) { \
                corners[index] = point.xyz; \
                found |= 1u << uint(index); \
            } \
        }
#define BREASTPLATE_FOUR(A, B, C, D) \
        BREASTPLATE_LANE(A) BREASTPLATE_LANE(B) BREASTPLATE_LANE(C) BREASTPLATE_LANE(D)
        BREASTPLATE_FOUR( 0,  1,  2,  3)
        BREASTPLATE_FOUR( 4,  5,  6,  7)
        BREASTPLATE_FOUR( 8,  9, 10, 11)
        BREASTPLATE_FOUR(12, 13, 14, 15)
        BREASTPLATE_FOUR(16, 17, 18, 19)
        BREASTPLATE_FOUR(20, 21, 22, 23)
        BREASTPLATE_FOUR(24, 25, 26, 27)
        BREASTPLATE_FOUR(28, 29, 30, 31)
        BREASTPLATE_FOUR(32, 33, 34, 35)
        BREASTPLATE_FOUR(36, 37, 38, 39)
        BREASTPLATE_FOUR(40, 41, 42, 43)
        BREASTPLATE_FOUR(44, 45, 46, 47)
        BREASTPLATE_FOUR(48, 49, 50, 51)
        BREASTPLATE_FOUR(52, 53, 54, 55)
        BREASTPLATE_FOUR(56, 57, 58, 59)
        BREASTPLATE_FOUR(60, 61, 62, 63)
#undef BREASTPLATE_FOUR
#undef BREASTPLATE_LANE

        if (found != 15u) return;
        vec3 right = corners[0] - corners[1];
        vec3 down = corners[2] - corners[1];
        float height = length(down);
        orientation = height > 20.0 ? -1.0 : 1.0;
        vec3 forward = orientation * normalize(cross(down, right));
        pose = mat3(right, down, forward * height);
        anchor = corners[1];
    }

    if (metadata.a == 255) {
        uv = vec2(127.5 / 128.0, 31.5 / 64.0);
        return;
    }

    vec3 points[4];
    for (int i = 0; i < 4; i++) {
        points[i] = pose * vec3(breastplate_coordinate(5*i),
                                breastplate_coordinate(5*i+1),
                                breastplate_coordinate(5*i+2));
    }
    position = anchor + points[corner];
    vec3 faceNormal = cross(points[2] - points[1], points[0] - points[1]);
    normal = length(faceNormal) > 0.0001 ? orientation * normalize(faceNormal) : originalNormal;
    uv = vec2(breastplate_coordinate(5*corner+3), breastplate_coordinate(5*corner+4));
}
