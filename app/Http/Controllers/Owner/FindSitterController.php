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

        $searchOwner = clone $owner;
        $customLocation = $request->filled('service_location')
            ? trim($request->string('service_location'))
            : null;

        $hasCustomCoords = false;

        if ($customLocation !== null) {
            $searchOwner->location = $customLocation;

            if ($request->filled(['latitude', 'longitude'])) {
                $searchOwner->latitude  = $request->float('latitude');
                $searchOwner->longitude = $request->float('longitude');
                $hasCustomCoords = true;
            }
        }

        $isPetMatched = $request->filled('pet_id');
        $pet = null;

        if ($isPetMatched) {
            $pet = Pet::where('user_id', $owner->id)
                ->findOrFail($request->integer('pet_id'));
        }

        // Text-based service location search (when owner is away or booking for a specific area without coords)
        if ($customLocation !== null && ! $hasCustomCoords) {
            $needle = mb_strtolower($customLocation);

            $sitters = ($isPetMatched
                ? $this->matcher->findMatches($pet, $searchOwner, 100, false)
                : $this->matcher->findGeneralMatches($searchOwner, 100, false)
            )->filter(function ($sitter) use ($needle) {
                $haystack = mb_strtolower(trim(
                    ($sitter->location ?? '') . ' ' . ($sitter->address ?? '')
                ));

                return str_contains($haystack, $needle);
            })->take(18)->values();
        } else {
            // Coordinate/distance-based matching within MAX_DISTANCE_KM
            $sitters = $isPetMatched
                ? $this->matcher->findMatches($pet, $searchOwner, 18, true)
                : $this->matcher->findGeneralMatches($searchOwner, 18, true);
        }

        return view('owner.find_sitter', compact('sitters', 'pets', 'isPetMatched'));
    }
}
