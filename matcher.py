"""
FindIt Visual Matching & Similarity Engine
Extracts high-dimensional visual feature embeddings from item photos
and computes multi-modal similarity (visual cosine similarity + location + category).
"""

import math
import numpy as np
from PIL import Image, ImageOps, ImageFilter
import io
import base64

class VisualMatcher:
    def __init__(self):
        # We define a 192-dimensional visual feature vector:
        # - 64 dims: 4x4 spatial block average color & intensity (captures spatial structure)
        # - 64 dims: Multi-bin HSV color histogram (captures dominant palette and color tone)
        # - 32 dims: Edge & gradient direction moments (captures object shape and contour)
        # - 32 dims: Texture & contrast distribution
        self.vector_dim = 192

    def load_image(self, image_source):
        """
        Accepts a file path, PIL Image, bytes, or base64 data URL.
        Returns an RGB PIL Image.
        """
        if isinstance(image_source, Image.Image):
            return image_source.convert('RGB')
        
        if isinstance(image_source, str):
            if image_source.startswith('data:image'):
                # Base64 data URL
                header, encoded = image_source.split(',', 1)
                img_data = base64.b64decode(encoded)
                return Image.open(io.BytesIO(img_data)).convert('RGB')
            else:
                # File path
                return Image.open(image_source).convert('RGB')
                
        if isinstance(image_source, (bytes, bytearray)):
            return Image.open(io.BytesIO(image_source)).convert('RGB')

        raise ValueError("Unsupported image source type")

    def extract_embedding(self, image_source):
        """
        Extracts a normalized float embedding vector (192-d) from an image.
        """
        try:
            img = self.load_image(image_source)
        except Exception as e:
            # Fallback random deterministic unit vector if image fails to load
            vec = np.ones(self.vector_dim, dtype=np.float32)
            return (vec / np.linalg.norm(vec)).tolist()

        # Resize to standard analysis size (128x128)
        img_resized = img.resize((128, 128), Image.Resampling.BILINEAR)
        arr = np.array(img_resized, dtype=np.float32) / 255.0  # (128, 128, 3)

        # 1. Spatial 4x4 grid representation (4x4 = 16 blocks * 4 metrics = 64 features)
        # Metrics per block: Mean R, Mean G, Mean B, Luminance std
        spatial_features = []
        block_h, block_w = 32, 32
        for i in range(4):
            for j in range(4):
                block = arr[i*block_h:(i+1)*block_h, j*block_w:(j+1)*block_w, :]
                mean_r = float(np.mean(block[:, :, 0]))
                mean_g = float(np.mean(block[:, :, 1]))
                mean_b = float(np.mean(block[:, :, 2]))
                lum = 0.299 * block[:, :, 0] + 0.587 * block[:, :, 1] + 0.114 * block[:, :, 2]
                std_lum = float(np.std(lum))
                spatial_features.extend([mean_r, mean_g, mean_b, std_lum])

        # 2. Color distribution histogram in HSV space (64 features)
        hsv_img = img_resized.convert('HSV')
        hsv_arr = np.array(hsv_img, dtype=np.float32)
        h_channel = hsv_arr[:, :, 0] / 255.0
        s_channel = hsv_arr[:, :, 1] / 255.0
        v_channel = hsv_arr[:, :, 2] / 255.0

        h_hist, _ = np.histogram(h_channel, bins=32, range=(0.0, 1.0))
        s_hist, _ = np.histogram(s_channel, bins=16, range=(0.0, 1.0))
        v_hist, _ = np.histogram(v_channel, bins=16, range=(0.0, 1.0))

        color_features = np.concatenate([
            h_hist / (np.sum(h_hist) + 1e-6),
            s_hist / (np.sum(s_hist) + 1e-6),
            v_hist / (np.sum(v_hist) + 1e-6)
        ]).tolist()

        # 3. Edge and gradient moments (32 features)
        gray = img_resized.convert('L')
        edge_img = gray.filter(ImageFilter.FIND_EDGES)
        edge_arr = np.array(edge_img, dtype=np.float32) / 255.0

        # Subdivide into 4x4 edge density and variance
        edge_features = []
        for i in range(4):
            for j in range(4):
                eblock = edge_arr[i*block_h:(i+1)*block_h, j*block_w:(j+1)*block_w]
                edge_features.append(float(np.mean(eblock)))
                edge_features.append(float(np.std(eblock)))

        # 4. Global Contrast, Luminance Moments & Aspect Dynamics (32 features)
        gray_arr = np.array(gray, dtype=np.float32) / 255.0
        lum_hist, _ = np.histogram(gray_arr, bins=28, range=(0.0, 1.0))
        lum_hist = (lum_hist / (np.sum(lum_hist) + 1e-6)).tolist()
        aspect_ratio = min(img.width / max(img.height, 1), 3.0) / 3.0
        contrast = float(np.std(gray_arr))
        saturation_mean = float(np.mean(s_channel))
        sharpness = float(np.mean(edge_arr))
        global_features = lum_hist + [aspect_ratio, contrast, saturation_mean, sharpness]

        # Combine all features into dense vector
        full_vector = np.array(spatial_features + color_features + edge_features + global_features, dtype=np.float32)

        # L2 Normalization
        norm = np.linalg.norm(full_vector)
        if norm > 1e-7:
            full_vector = full_vector / norm
        else:
            full_vector = np.ones_like(full_vector) / np.sqrt(len(full_vector))

        return full_vector.tolist()

    def cosine_similarity(self, vec_a, vec_b):
        """
        Computes cosine similarity between two float vectors. Range: 0.0 to 1.0.
        """
        if not vec_a or not vec_b or len(vec_a) != len(vec_b):
            return 0.0
        a = np.array(vec_a, dtype=np.float32)
        b = np.array(vec_b, dtype=np.float32)
        norm_a = np.linalg.norm(a)
        norm_b = np.linalg.norm(b)
        if norm_a == 0 or norm_b == 0:
            return 0.0
        dot = float(np.dot(a, b) / (norm_a * norm_b))
        # Clip to [0, 1] range for intuitive confidence representation
        return max(0.0, min(1.0, (dot + 1.0) / 2.0 if dot < 0 else dot))

    def compute_match_score(self, query_item, candidate_item):
        """
        Multi-modal matching score combining:
        - Visual similarity (70%)
        - Category match (15%)
        - Location match (15%)
        Returns dict with total score, visual_sim, location_bonus, category_bonus, and reason tags.
        """
        visual_sim = self.cosine_similarity(query_item.get('embedding', []), candidate_item.get('embedding', []))

        reasons = []
        category_match = False
        if query_item.get('category') and candidate_item.get('category'):
            if query_item['category'].strip().lower() == candidate_item['category'].strip().lower():
                category_match = True
                reasons.append(f"Matching category: {query_item['category']}")

        location_match = False
        same_zone = False
        q_loc = (query_item.get('location') or '').strip().lower()
        c_loc = (candidate_item.get('location') or '').strip().lower()
        if q_loc and c_loc:
            if q_loc == c_loc:
                location_match = True
                reasons.append(f"Identical campus location: {candidate_item.get('location')}")
            elif self._are_nearby_zones(q_loc, c_loc):
                same_zone = True
                reasons.append(f"Nearby campus zone: {candidate_item.get('location')}")

        # Text keyword overlap bonus
        q_text = f"{query_item.get('title', '')} {query_item.get('description', '')}".lower()
        c_text = f"{candidate_item.get('title', '')} {candidate_item.get('description', '')}".lower()
        text_keywords = [w for w in q_text.split() if len(w) > 3]
        matched_words = [w for w in text_keywords if w in c_text]
        if matched_words:
            reasons.append(f"Keyword match: {', '.join(set(matched_words[:3]))}")

        # Visual confidence categorization
        if visual_sim >= 0.88:
            reasons.insert(0, f"High visual pattern match ({int(visual_sim * 100)}%)")
        elif visual_sim >= 0.75:
            reasons.insert(0, f"Strong color & contour similarity ({int(visual_sim * 100)}%)")
        elif visual_sim >= 0.60:
            reasons.insert(0, f"Moderate visual match ({int(visual_sim * 100)}%)")

        # Weighted calculation
        cat_bonus = 0.15 if category_match else 0.0
        loc_bonus = 0.15 if location_match else (0.07 if same_zone else 0.0)

        total_score = (visual_sim * 0.70) + cat_bonus + loc_bonus
        total_score = min(0.99, max(0.05, total_score))

        return {
            "score": round(total_score, 4),
            "percentage": int(round(total_score * 100)),
            "visual_similarity": round(visual_sim, 4),
            "visual_percentage": int(round(visual_sim * 100)),
            "category_match": category_match,
            "location_match": location_match,
            "reasons": reasons
        }

    def _are_nearby_zones(self, loc1, loc2):
        """Checks if two locations are in adjacent campus zones at LPU."""
        academic_blocks = ['block 34', 'block 36', 'block 38', 'block 32', 'block 28', 'school of cs']
        central_hubs = ['central library', 'unimall', 'central mess', 'food court']
        hostels_boys = ['bh-1', 'bh-2', 'bh-3', 'bh-4', 'bh-5', 'bh-6', 'bh-7', 'bh-8']
        hostels_girls = ['gh-1', 'gh-2', 'gh-3', 'gh-4', 'gh-5', 'gh-6']

        for group in [academic_blocks, central_hubs, hostels_boys, hostels_girls]:
            if any(k in loc1 for k in group) and any(k in loc2 for k in group):
                return True
        return False

# Global singleton
matcher = VisualMatcher()
