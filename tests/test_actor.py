import numpy as np
import torch

from agents.policy import Policy, Views

MOVES, ACTIONS, TARGETS, DRAWS = 9, 4, 5, 4000


def test_it_chooses_like_the_network_in_pytorch() -> None:
    """With evenly spread luck, every choice must come up as often as its probability says."""
    torch.manual_seed(5)
    policy = Policy(7, MOVES, ACTIONS, TARGETS, hidden=18)  # neither divides by 4
    with torch.no_grad():
        policy.actor[-1].get_parameter("weight").mul_(300.0)  # some choices much better than others
    seen = torch.randn(6, 7)
    seen[:, 2:] *= torch.rand(6, 5) > 0.5
    masks = [torch.rand(6, *shape) > 0.4 for shape in ((MOVES,), (ACTIONS,), (ACTIONS, TARGETS))]
    for mask in masks:
        mask[..., 1] = True
    views = Views(seen, *masks)
    with torch.no_grad():
        moves, actions, targets = (part.exp().numpy() for part in policy._choices(views))

    luck, player = (np.arange(DRAWS) + 0.5) / DRAWS, policy.player()
    for row in range(6):
        decisions = np.zeros((DRAWS, 3), np.int64)
        many = [part[row : row + 1].expand(DRAWS, *part.shape[1:]).numpy() for part in views]
        player.act(many, np.arange(DRAWS), np.stack((luck, luck, luck[::-1]), axis=1), decisions)
        move, action, _ = decisions.T
        for chosen, wanted in ((move, moves[row]), (action, actions[row])):
            share = np.bincount(chosen, minlength=len(wanted)) / DRAWS
            assert np.abs(share - wanted).max() < 2 / DRAWS
        assert views.targets[row][action, decisions[:, 2]].all()

        only = torch.zeros(1, ACTIONS, dtype=torch.bool)
        for kind in range(ACTIONS):
            only[:] = False
            only[0, kind] = True
            many[2] = only.expand(DRAWS, ACTIONS).numpy()
            player.act(many, np.arange(DRAWS), np.stack((luck, luck, luck), axis=1), decisions)
            share = np.bincount(decisions[:, 2], minlength=TARGETS) / DRAWS
            assert np.abs(share - targets[row, kind]).max() < 2 / DRAWS
