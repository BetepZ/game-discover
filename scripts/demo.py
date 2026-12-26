import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.recommender_hybrid import load_recommender

r = load_recommender()
t = r.games.set_index("game_id")["title"]
print("Cold-start (18-24, Male, Indonesia) [demo]:",
      t.loc[r.recommend_for({}, ("18-24", "Male", "Indonesia"), k=5, mode="demo")].tolist())
print("Cold-start tanpa demografis [fallback popularitas]:",
      t.loc[r.recommend_for({}, None, k=5, mode="hybrid")].tolist())
g = int(r.gids[0])
print("Game:", t.loc[g])
print("Game Serupa (item-based CF):", t.loc[r.similar_games(g, k=5)].tolist())
