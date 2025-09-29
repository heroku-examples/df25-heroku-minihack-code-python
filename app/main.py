from fastapi import FastAPI
import heroku_applink as sdk
from pydantic import BaseModel
import time
from typing import List, Dict
from fastapi import HTTPException

config = sdk.Config(request_timeout=5)

app = FastAPI()
app.add_middleware(sdk.IntegrationAsgiMiddleware, config=config)


@app.get("/")
def get_root():
    return {"root": "page"}


# Pydantic models for ShippingOptionsService
class CalculateShippingOptionsRequest(BaseModel):
    productId: str

class Dimensions(BaseModel):
    length: float
    width: float
    height: float

class ProductInfo(BaseModel):
    productId: str
    name: str
    weight: float
    dimensions: Dimensions
    category: str
    price: float

class ShippingOption(BaseModel):
    carrier: str
    service: str
    estimatedDeliveryDays: int
    cost: float
    carbonFootprint: float

class CalculateShippingOptionsResponse(BaseModel):
    product: ProductInfo
    shippingOptions: List[ShippingOption]
    recommendedOption: ShippingOption
    timestamp: str
    units: Dict[str, str]

@app.post("/api/calculateShippingOptions", response_model=CalculateShippingOptionsResponse)
async def calculate_shipping_options(request: CalculateShippingOptionsRequest):
    option1 = ShippingOption(
        carrier="CodyShipping",
        service="Standard Delivery",
        estimatedDeliveryDays=5,
        cost=9.99,
        carbonFootprint=2.2,
    )
    option2 = ShippingOption(
        carrier="AstroShipping",
        service="Express Delivery",
        estimatedDeliveryDays=2,
        cost=19.99,
        carbonFootprint=3.5,
    )
    option3 = ShippingOption(
        carrier="AppyShipping",
        service="Overnight Shipping",
        estimatedDeliveryDays=1,
        cost=29.99,
        carbonFootprint=4.8,
    )
    
    response = CalculateShippingOptionsResponse(
        product=ProductInfo(
            productId=request.productId,
            name="Smart Gadget X",
            weight=1.25,
            dimensions=Dimensions(length=30, width=20, height=15),
            category="Electronics",
            price=99.99,
        ),
        shippingOptions=[option1, option2, option3],
        recommendedOption=option1,
        timestamp=str(time.time()),
        units={
            "weight": "kg",
            "dimensions": "cm",
            "cost": "USD",
            "carbonFootprint": "kg CO2",
        }
    )
    return response


# Pydantic models for FinanceAgreementService
class FinanceCalculationRequest(BaseModel):
    customerId: str
    vehicleId: str
    maxInterestRate: float
    downPayment: float
    years: int

class FinanceOffer(BaseModel):
    finalCarPrice: float
    adjustedInterestRate: float
    monthlyPayment: float
    loanTermMonths: int
    totalFinancingCost: float

class FinanceCalculationResponse(BaseModel):
    recommendedFinanceOffer: FinanceOffer


@app.post("/api/calculateFinanceAgreement", response_model=FinanceCalculationResponse)
async def calculate_finance_agreement(request: FinanceCalculationRequest):
    data_api = sdk.get_client_context().data_api
    soql = f"SELECT Id, Price__c FROM Vehicle_Model__c WHERE Id = '{request.vehicleId}'"
    result = await data_api.query(soql)

    if not result.records:
        raise HTTPException(status_code=404, detail="Vehicle not found in Salesforce.")

    vehicle = result.records[0]
    vehicle_price = float(vehicle.fields["Price__c"])

    loan_amount = vehicle_price - request.downPayment
    annual_interest_rate = min(3.5, request.maxInterestRate)
    loan_term_months = request.years * 12

    monthly_interest_rate = (annual_interest_rate / 100) / 12
    if monthly_interest_rate > 0:
        monthly_payment = (loan_amount * monthly_interest_rate) / (1 - (1 + monthly_interest_rate) ** -loan_term_months)
    else:
        monthly_payment = loan_amount / loan_term_months
        
    total_financing_cost = monthly_payment * loan_term_months

    offer = FinanceOffer(
        finalCarPrice=vehicle_price,
        adjustedInterestRate=annual_interest_rate,
        monthlyPayment=monthly_payment,
        loanTermMonths=loan_term_months,
        totalFinancingCost=total_financing_cost,
    )

    return FinanceCalculationResponse(recommendedFinanceOffer=offer)


# Pydantic models for CarbonFootprintService
class CarbonFootprintRequest(BaseModel):
    flightId: str

class FlightInfo(BaseModel):
    flightNumber: str
    departureAirport: str
    arrivalAirport: str
    distanceKm: int
    passengerCount: int

class EmissionsData(BaseModel):
    totalCo2Kg: float
    co2PerPassengerKg: float
    co2PerKmKg: float

class Methodology(BaseModel):
    calculationBasis: str
    fuelToCo2Ratio: float
    radiativeForcingMultiplier: float
    dataSource: str

class CarbonFootprintResponse(BaseModel):
    flight: FlightInfo
    emissions: EmissionsData
    methodology: Methodology
    timestamp: str
    units: Dict[str, str]

ECONOMY = "Economy"
BUSINESS = "Business"
FIRST_CLASS = "FirstClass"

def estimate_distance(origin: str, destination: str) -> int:
    sample_distances = {
        "LAX-SFO": 543,
        "SFO-LAX": 543,
        "JFK-SFO": 4162,
        "SFO-JFK": 4162,
    }
    return sample_distances.get(f"{origin}-{destination}", 500)

def get_emission_factor_per_km(seat_class: str, distance_km: int) -> float:
    is_long_haul = distance_km > 1500
    if seat_class.lower() == ECONOMY.lower():
        return 0.102 if is_long_haul else 0.158
    elif seat_class.lower() == BUSINESS.lower():
        return 0.293 if is_long_haul else 0.287
    elif seat_class.lower() == FIRST_CLASS.lower():
        return 0.435 if is_long_haul else 0.474
    return 0.158  # Default to economy

@app.post("/api/calculateCarbonFootprint", response_model=CarbonFootprintResponse)
async def calculate_carbon_footprint(request: CarbonFootprintRequest):
    data_api = sdk.get_client_context().data_api

    # Query Flight details
    flight_soql = f"SELECT Airline__c, Origin_Airport_Code__c, Destination_Airport_Code__c FROM Flight__c WHERE Id = '{request.flightId}'"
    flight_result = await data_api.query(flight_soql)

    if not flight_result.records:
        raise HTTPException(status_code=404, detail="Flight not found in Salesforce.")

    flight = flight_result.records[0]
    airline = flight.fields["Airline__c"]
    origin_airport = flight.fields["Origin_Airport_Code__c"]
    destination_airport = flight.fields["Destination_Airport_Code__c"]

    distance_km = estimate_distance(origin_airport, destination_airport)

    # Query checked-in passengers
    booking_soql = f"SELECT Class__c FROM Booking__c WHERE Flight__c = '{request.flightId}'"
    booking_result = await data_api.query(booking_soql)

    checked_in_economy = 0
    checked_in_business = 0
    checked_in_first_class = 0

    for booking in booking_result.records:
        seat_class = booking.fields["Class__c"]
        if seat_class.lower() == ECONOMY.lower():
            checked_in_economy += 1
        elif seat_class.lower() == BUSINESS.lower():
            checked_in_business += 1
        elif seat_class.lower() == FIRST_CLASS.lower():
            checked_in_first_class += 1

    # Calculate emissions
    total_checked_in_passengers = checked_in_economy + checked_in_business + checked_in_first_class
    
    total_co2_kg = (checked_in_economy * get_emission_factor_per_km(ECONOMY, distance_km) * distance_km) + \
                   (checked_in_business * get_emission_factor_per_km(BUSINESS, distance_km) * distance_km) + \
                   (checked_in_first_class * get_emission_factor_per_km(FIRST_CLASS, distance_km) * distance_km)

    co2_per_passenger_kg = total_co2_kg / total_checked_in_passengers if total_checked_in_passengers > 0 else 0
    co2_per_km_kg = total_co2_kg / distance_km if distance_km > 0 else 0

    # Build response
    response = CarbonFootprintResponse(
        flight=FlightInfo(
            flightNumber=f"{airline}-{request.flightId}",
            departureAirport=origin_airport,
            arrivalAirport=destination_airport,
            distanceKm=distance_km,
            passengerCount=total_checked_in_passengers
        ),
        emissions=EmissionsData(
            totalCo2Kg=total_co2_kg,
            co2PerPassengerKg=co2_per_passenger_kg,
            co2PerKmKg=co2_per_km_kg
        ),
        methodology=Methodology(
            calculationBasis="DEFRA 2023 emission factors per passenger-km",
            fuelToCo2Ratio=3.16,
            radiativeForcingMultiplier=1.9,
            dataSource="DEFRA & ICAO Aviation Emissions Guidelines"
        ),
        timestamp=str(time.time()),
        units={
            "distance": "km",
            "emissions": "kg CO2e"
        }
    )
    return response
