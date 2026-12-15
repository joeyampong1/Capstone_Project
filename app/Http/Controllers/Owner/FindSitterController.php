<?php

namespace App\Http\Controllers\Owner;

use App\Http\Controllers\Controller;
use App\Models\Pet;
use App\Services\MatchingService;
use Illuminate\Http\Request;

class FindSitterController extends Controller
{
    public function __construct(private MatchingService $matcher) {}

    public function index(Request $request)
    {
        $owner = auth()->user();
        $pets  = Pet::where('user_id', $owner->id)->get();

        // Use custom service_location if entered, otherwise default to owner's location
        $searchOwner = clone $owner;
        if ($request->filled('service_location')) {
            $searchOwner->location = trim($request->string('service_location'));
        }

        $isPetMatched = $request->filled('pet_id');

        // Limit to 18 sitters (6 rows x 3 cards on desktop)
        if ($isPetMatched) {
            $pet = Pet::where('user_id', $owner->id)
                ->findOrFail($request->integer('pet_id'));

            $sitters = $this->matcher->findMatches($pet, $searchOwner, 18);
        } else {
            // Default: general ranking (includes new, public, active sitters)
            $sitters = $this->matcher->findGeneralMatches($searchOwner, 18);
        }

        return view('owner.find_sitter', compact('sitters', 'pets', 'isPetMatched'));
    }
}
