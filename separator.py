from PIL import Image
import imagehash
import os
from collections import defaultdict

def prefilter_with_phash(directory, threshold=5):
    """
    Prefilter images using pHash to create groups of potentially similar images.
    Returns a dictionary mapping pHash values to lists of image paths.
    """
    phash_groups = defaultdict(list)
    
    print("Prefiltering images with pHash...")
    image_files = [f for f in os.listdir(directory) 
                   if f.lower().endswith(('.png', '.jpg', '.jpeg', '.bmp', '.gif', '.webp'))]
    
    for filename in image_files:
        filepath = os.path.join(directory, filename)
        try:
            with Image.open(filepath) as img:
                phash = imagehash.phash(img)
                phash_groups[phash].append(filepath)
        except Exception as e:
            print(f"Error processing {filename}: {e}")
    
    # Group similar pHashes together (within threshold)
    similar_groups = []
    processed = set()
    
    for phash1, files1 in phash_groups.items():
        if phash1 in processed:
            continue
        
        group = files1.copy()
        processed.add(phash1)
        
        for phash2, files2 in phash_groups.items():
            if phash2 not in processed and phash1 - phash2 <= threshold:
                group.extend(files2)
                processed.add(phash2)
        
        if len(group) > 1:
            similar_groups.append(group)
    
    print(f"Found {len(similar_groups)} groups of potentially similar images")
    return similar_groups

def get_image_resolution(filepath):
    """Get the resolution (width * height) of an image."""
    try:
        with Image.open(filepath) as img:
            return img.size[0] * img.size[1]
    except:
        return 0

def are_duplicates(img1_path, img2_path, phash_threshold=5, ahash_threshold=5, whash_threshold=5):
    """
    Compare two images using pHash, aHash, and wHash.
    Returns True if images are considered duplicates based on all three hashes.
    """
    try:
        with Image.open(img1_path) as img1, Image.open(img2_path) as img2:
            phash1 = imagehash.phash(img1)
            phash2 = imagehash.phash(img2)
            
            ahash1 = imagehash.average_hash(img1)
            ahash2 = imagehash.average_hash(img2)
            
            whash1 = imagehash.whash(img1)
            whash2 = imagehash.whash(img2)
            
            phash_diff = phash1 - phash2
            ahash_diff = ahash1 - ahash2
            whash_diff = whash1 - whash2
            
            # Consider duplicates if at least 2 out of 3 hashes match within threshold
            matches = sum([
                phash_diff <= phash_threshold,
                ahash_diff <= ahash_threshold,
                whash_diff <= whash_threshold
            ])
            
            return matches >= 2
    except Exception as e:
        print(f"Error comparing images: {e}")
        return False

def remove_duplicates(directory):
    """
    Remove duplicate images from directory, keeping the highest resolution versions.
    Uses pHash for prefiltering and pHash, aHash, wHash for final comparison.
    """
    if not os.path.exists(directory):
        print(f"Directory {directory} does not exist!")
        return
    
    # Step 1: Prefilter with pHash
    similar_groups = prefilter_with_phash(directory)
    
    if not similar_groups:
        print("No duplicate images found.")
        return
    
    # Step 2: Process each group and remove duplicates
    total_removed = 0
    
    for group_idx, group in enumerate(similar_groups, 1):
        print(f"\nProcessing group {group_idx}/{len(similar_groups)} ({len(group)} images)...")
        
        to_remove = set()
        
        # Compare each pair in the group
        for i in range(len(group)):
            if group[i] in to_remove:
                continue
                
            for j in range(i + 1, len(group)):
                if group[j] in to_remove:
                    continue
                
                if are_duplicates(group[i], group[j]):
                    res_i = get_image_resolution(group[i])
                    res_j = get_image_resolution(group[j])
                    
                    # Keep the higher resolution image
                    if res_i >= res_j:
                        to_remove.add(group[j])
                        print(f"  Marking for removal: {os.path.basename(group[j])} (keeping higher res)")
                    else:
                        to_remove.add(group[i])
                        print(f"  Marking for removal: {os.path.basename(group[i])} (keeping higher res)")
                        break
        
        # Remove duplicates
        for filepath in to_remove:
            try:
                os.remove(filepath)
                total_removed += 1
                print(f"  Removed: {os.path.basename(filepath)}")
            except Exception as e:
                print(f"  Error removing {filepath}: {e}")
    
    print(f"\n{'='*50}")
    print(f"Total duplicates removed: {total_removed}")
    print(f"{'='*50}")

if __name__ == "__main__":
    directory = "downloaded_images"
    remove_duplicates(directory)