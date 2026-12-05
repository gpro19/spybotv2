"""Bank kata dan pemilih kata untuk permainan.

Setiap kelompok berisi 3 kata yang berdekatan maknanya. Satu kata dipilih
untuk warga, satu untuk spy, dan seluruh kelompok dipakai sebagai daftar
kata terlarang saat pemain mendeskripsikan kata mereka.
"""
import random
import threading
from collections import deque

KATA = {
    # Animals (60+ carefully paired words)
    "Hewan": [
        ["Singa", "Harimau", "Macan Tutul"],  # Big cats
        ["Serigala", "Jakal", "Dingo"],       # Wild dogs
        ["Kuda", "Zebra", "Keledai"],         # Equines
        ["Gajah", "Badak", "Kuda Nil"],       # Large mammals
        ["Orangutan", "Gorila", "Simpanse"],  # Great apes
        ["Panda", "Beruang", "Koala"],        # Bear-like
        ["Burung Hantu", "Elang", "Falcon"],  # Birds of prey
        ["Flamingo", "Bangau", "Pelikan"],    # Wading birds
        ["Kupu-kupu", "Capung", "Belalang"],  # Insects
        ["Ular", "Kadal", "Biawak"],          # Reptiles
        ["Lumba-lumba", "Paus", "Hiu"],       # Marine mammals
        ["Ayam", "Bebek", "Angsa"],           # Poultry
        ["Sapi", "Kerbau", "Kambing"],        # Livestock
        ["Kucing", "Anjing", "Hamster"],      # Pets
        ["Kelelawar", "Burung", "Lebah"],     # Flying animals
        ["Pinguin", "Beruang Kutub", "Anjing Laut"], # Arctic
        ["Jerapah", "Rusa", "Kijang"],        # Long-necked
        ["Semut", "Kecoa", "Nyamuk"],         # Small insects
        ["Ikan Mas", "Ikan Lele", "Ikan Nila"], # Freshwater fish
        ["Burung Merpati", "Burung Gagak", "Burung Rajawali"] # Common birds
    ],

    # Foods (80+ carefully paired words)  
    "Makanan": [
        ["Sate Ayam", "Sate Kambing", "Sosis"],  # Skewered meats
        ["Nasi Goreng", "Mie Goreng", "Bihun"],  # Fried staples
        ["Rendang", "Semur", "Gulai"],           # Saucy meats
        ["Bakso", "Pempek", "Otak-otak"],        # Shaped meats
        ["Martabak", "Panekuk", "Wafel"],        # Griddle cakes
        ["Es Krim", "Es Potong", "Sherbet"],     # Frozen treats
        ["Pizza", "Lasagna", "Cannelloni"],      # Italian
        ["Sushi", "Sashimi", "Onigiri"],         # Japanese
        ["Croissant", "Danish", "Pain au Chocolat"], # Pastries
        ["Coklat", "Truffle", "Fudge"],          # Chocolates
        ["Burger", "Hotdog", "Sandwich"],        # Fast food
        ["Taco", "Burrito", "Quesadilla"],       # Mexican
        ["Dimsum", "Baozi", "Wonton"],           # Chinese
        ["Curry", "Biryani", "Naan"],            # Indian
        ["Kebab", "Shawarma", "Falafel"],        # Middle Eastern
        ["Ramen", "Udon", "Soba"],               # Japanese noodles
        ["Pasta", "Spaghetti", "Macaroni"],      # Italian pasta
        ["Salad", "Caesar", "Coleslaw"],         # Salads
        ["Steak", "Roast Beef", "BBQ Ribs"],     # Grilled meat
        ["Soup", "Bisque", "Chowder"],           # Soups
        ["Donat", "Muffin", "Cupcake"],          # Sweet treats
        ["Kopi", "Teh", "Jus"],                  # Beverages
        ["Keripik", "Popcorn", "Kacang"],        # Snacks
        ["Yogurt", "Pudding", "Jelly"],          # Desserts
        ["Roti", "Bagel", "Pretzel"],            # Bread
        ["Ayam Goreng", "Ayam Bakar", "Ayam Panggang"] # Chicken dishes
    ],

    # Professional (50+ paired occupations)
    "Profesi": [
        ["Dokter", "Perawat", "Bidan"],         # Medical
        ["Guru", "Dosen", "Pelatih"],           # Educators
        ["Programmer", "Hacker", "IT Support"],  # Tech
        ["Koki", "Baker", "Barista"],           # Food
        ["Penyanyi", "Musisi", "DJ"],           # Music
        ["Aktor", "Sutradara", "Produser"],     # Film
        ["Polisi", "Tentara", "Satpam"],        # Security
        ["Arsitek", "Insinyur", "Surveyor"],    # Construction
        ["Pilot", "Pramugari", "ATC"],          # Aviation
        ["Petani", "Nelayan", "Peternak"],      # Agriculture
        ["Dokter Gigi", "Psikolog", "Terapis"], # Healthcare
        ["Lawyer", "Hakim", "Jaksa"],           # Legal
        ["Jurnalis", "Reporter", "Editor"],     # Media
        ["Fotografer", "Videografer", "Animator"], # Visual arts
        ["Pemadam Kebakaran", "Paramedis", "Relawan"], # Emergency
        ["Bankir", "Akuntan", "Auditor"],       # Finance
        ["Sales", "Marketing", "PR"],           # Business
        ["Mekanik", "Teknisi", "Electrician"],  # Technical
        ["Desainer", "Artist", "Sculptor"],     # Creative
        ["Scientist", "Researcher", "Lab Tech"], # Science
        ["Tukang", "Welder", "Carpenter"],      # Crafts
        ["Supir", "Kurir", "Ojek"],             # Transport
        ["Cleaning Service", "Gardener", "Maid"], # Service
        ["Entrepreneur", "CEO", "Manager"],     # Leadership
        ["Influencer", "Content Creator", "Streamer"] # Modern jobs
    ],

    # Sports (40+ similar terms)
    "Olahraga": [
        ["Sepak Bola", "Futsal", "Rugby"],     # Ball sports
        ["Basket", "Netball", "Voli"],         # Net sports
        ["Tenis", "Bulu Tangkis", "Squash"],   # Racket sports
        ["Renang", "Menyelam", "Polo Air"],    # Water sports
        ["Lari", "Maraton", "Lari Estafet"],   # Running
        ["Binaraga", "Angkat Besi", "Crossfit"], # Strength
        ["Panahan", "Menembak", "Lempar Tombak"], # Precision
        ["Balap Motor", "Balap Mobil", "Drag Race"], # Motorsports
        ["Golf", "Mini Golf", "Driving Range"], # Golf
        ["Ski", "Snowboard", "Ice Skating"],   # Winter sports
        ["Surfing", "Windsurfing", "Kitesurfing"], # Board sports
        ["Boxing", "MMA", "Karate"],           # Combat sports
        ["Yoga", "Pilates", "Aerobik"],        # Fitness
        ["Bowling", "Billiard", "Darts"],      # Indoor games
        ["Hiking", "Climbing", "Mountaineering"], # Outdoor
        ["Cycling", "BMX", "Mountain Bike"],   # Cycling
        ["Gymnastics", "Cheerleading", "Dance Sport"] # Performance
    ],
    
    # Office (40+ paired items)
    "Perkantoran": [
        ["Printer", "Scanner", "Fotokopi"],    # Office equipment
        ["Proyektor", "Monitor", "TV Kantor"], # Display
        ["Keyboard", "Mouse", "Trackpad"],     # Input devices
        ["Stapler", "Hole Punch", "Paper Clip"], # Stationery
        ["Kursi", "Meja", "Filing Cabinet"],   # Furniture
        ["Air Conditioner", "Kipas", "Pemanas"], # Climate
        ["Whiteboard", "Papan Tulis", "Flipchart"], # Writing
        ["ID Card", "Name Tag", "Visitor Pass"], # Identification
        ["Komputer", "Laptop", "Tablet"],      # Computing
        ["Telepon", "Intercom", "Fax"],        # Communication
        ["Lampu", "Spotlight", "Emergency Light"], # Lighting
        ["Amplop", "Map File", "Binder"],      # Storage
        ["Kertas", "Buku Catatan", "Sticky Note"], # Paper
        ["Kalkulator", "Absensi", "Jam Dinding"], # Tools
        ["Coffee Machine", "Water Dispenser", "Microwave"] # Pantry
    ],

    # Music (50+ similar terms)  
    "Musik": [
        ["Gitar", "Bass", "Ukulele"],         # Strings
        ["Piano", "Keyboard", "Organ"],       # Keys
        ["Drum", "Bongo", "Kendang"],         # Percussion
        ["Terompet", "Trombone", "Saxophone"], # Brass
        ["Flute", "Recorder", "Klarinet"],    # Woodwinds
        ["Pop", "Rock", "Jazz"],              # Genres
        ["Konser", "Festival", "Gig"],        # Events
        ["Spotify", "Apple Music", "Joox"],   # Streaming
        ["Violin", "Cello", "Viola"],         # Orchestra strings
        ["Harmonica", "Accordion", "Banjo"],  # Folk instruments
        ["Rap", "Hip Hop", "R&B"],            # Urban genres
        ["Classical", "Opera", "Symphony"],   # Classical
        ["Reggae", "Ska", "Dancehall"],       # Caribbean
        ["Country", "Blues", "Folk"],         # American
        ["Electronic", "Techno", "House"],    # Electronic
        ["Microphone", "Amplifier", "Speaker"], # Audio equipment
        ["Album", "Single", "EP"]             # Music formats
    ],

    # Nature (50+ similar items)
    "Alam": [
        ["Gunung", "Bukit", "Lembah"],        # Landforms
        ["Sungai", "Danau", "Rawa"],          # Water bodies
        ["Pantai", "Tebing", "Karst"],        # Coastal
        ["Hujan", "Salju", "Kabut"],          # Weather
        ["Matahari", "Bulan", "Bintang"],     # Celestial
        ["Daun", "Ranting", "Bunga"],         # Plant parts
        ["Pasir", "Kerikil", "Batu"],         # Minerals
        ["Angin", "Badai", "Tornado"],        # Wind
        ["Hutan", "Jungle", "Savana"],        # Ecosystems
        ["Laut", "Samudra", "Selat"],         # Water bodies
        ["Pohon", "Semak", "Rumput"],         # Vegetation
        ["Gua", "Jurang", "Ngarai"],          # Formations
        ["Air Terjun", "Sumber Air", "Mata Air"], # Water features
        ["Padang Rumput", "Ladang", "Kebun"], # Fields
        ["Awan", "Pelangi", "Petir"],         # Sky phenomena
        ["Musim Hujan", "Musim Kemarau", "Musim Semi"], # Seasons
        ["Sunrise", "Sunset", "Eclipse"]      # Time events
    ],

    # Tech (60+ similar terms)
    "Teknologi": [
        ["Smartphone", "Tablet", "Smartwatch"], # Devices
        ["WiFi", "Hotspot", "Ethernet"],      # Networking
        ["Android", "iOS", "Windows"],        # OS
        ["Python", "Java", "JavaScript"],     # Languages
        ["VR", "AR", "MR"],                   # Reality
        ["Drone", "Robot", "AI"],             # Robotics
        ["YouTube", "TikTok", "Instagram"],   # Platforms
        ["Bitcoin", "NFT", "Blockchain"],     # Web3
        ["Gaming", "Console", "PC Gaming"],   # Gaming
        ["Cloud", "Server", "Database"],      # Infrastructure
        ["Website", "App", "Software"],       # Applications
        ["Camera", "Webcam", "CCTV"],         # Imaging
        ["Headphone", "Speaker", "Microphone"], # Audio
        ["LED", "LCD", "OLED"],               # Display tech
        ["USB", "Bluetooth", "NFC"],          # Connectivity
        ["Laptop", "Desktop", "Workstation"], # Computers
        ["Internet", "Browser", "Search Engine"], # Web
        ["Email", "Chat", "Video Call"],      # Communication
        ["Streaming", "Download", "Upload"],  # Data transfer
        ["Antivirus", "Firewall", "VPN"]      # Security
    ],

    # Vehicles (30+ transport items)
    "Kendaraan": [
        ["Mobil", "Motor", "Sepeda"],         # Personal transport
        ["Bus", "Angkot", "Taxi"],            # Public transport
        ["Pesawat", "Helicopter", "Jet"],     # Aircraft
        ["Kapal", "Perahu", "Yacht"],         # Watercraft
        ["Kereta", "Subway", "Tram"],         # Rail transport
        ["Truk", "Pick-up", "Van"],              # Commercial
        ["Ambulans", "Pemadam", "Polisi"],    # Emergency vehicles
        ["Skateboard", "Scooter", "Hoverboard"], # Alternative
        ["Tank", "Jeep", "ATV"],              # Military/Off-road
        ["Bajaj", "Becak", "Delman"]          # Traditional
    ],

    # Colors (20+ color groups)
    "Warna": [
        ["Merah", "Maroon", "Pink"],          # Red family
        ["Biru", "Navy", "Turquoise"],        # Blue family
        ["Hijau", "Lime", "Emerald"],         # Green family
        ["Kuning", "Gold", "Cream"],          # Yellow family
        ["Ungu", "Violet", "Lavender"],       # Purple family
        ["Hitam", "Abu-abu", "Putih"],        # Neutral
        ["Orange", "Salmon", "Peach"]         # Orange family
    ],

    # Clothing (35+ fashion items)
    "Pakaian": [
        ["Baju", "Kaos", "Kemeja"],           # Tops
        ["Celana", "Jeans", "Rok"],           # Bottoms  
        ["Sepatu", "Sandal", "Boot"],         # Footwear
        ["Topi", "Helm", "Bandana"],          # Headwear
        ["Jaket", "Sweater", "Hoodie"],       # Outerwear
        ["Tas", "Ransel", "Dompet"],          # Accessories
        ["Jam Tangan", "Gelang", "Kalung"],   # Jewelry
        ["Kacamata", "Sunglasses", "Lens"],   # Eyewear
        ["Sarung Tangan", "Syal", "Ikat Pinggang"], # Accessories
        ["Kaos Kaki", "Legging", "Celana Pendek"], # Legwear
        ["Dress", "Blouse", "Tank Top"],      # Women's wear
        ["Jas", "Dasi", "Kemeja Formal"]      # Formal wear
    ],

    # House Items (40+ household objects)
    "Rumah": [
        ["Sofa", "Kursi", "Meja"],            # Living room
        ["Tempat Tidur", "Kasur", "Bantal"],  # Bedroom
        ["Kompor", "Kulkas", "Microwave"],    # Kitchen appliances
        ["TV", "Radio", "Speaker"],           # Entertainment
        ["Lampu", "Kipas", "AC"],             # Utilities
        ["Piring", "Gelas", "Sendok"],        # Tableware
        ["Lemari", "Rak", "Laci"],            # Storage
        ["Shower", "Bathtub", "Wastafel"],    # Bathroom
        ["Pintu", "Jendela", "Tangga"],       # Structure
        ["Karpet", "Tirai", "Lukisan"],       # Decoration
        ["Sapu", "Vacuum", "Lap"],            # Cleaning
        ["Jam Dinding", "Cermin", "Vas Bunga"], # Decor
        ["Setrika", "Mesin Cuci", "Pengering"], # Laundry
        ["Blender", "Toaster", "Rice Cooker"]  # Small appliances
    ],

    # School Items (25+ education related)
    "Sekolah": [
        ["Buku", "Notebook", "Diary"],        # Reading/Writing
        ["Pensil", "Pulpen", "Spidol"],       # Writing tools
        ["Penggaris", "Jangka", "Busur Derajat"], # Math tools
        ["Tas Sekolah", "Ransel", "Kotak Pensil"], # Bags
        ["Papan Tulis", "Proyektor", "Laptop"], # Teaching tools
        ["Meja", "Kursi", "Loker"],           # Furniture
        ["Perpustakaan", "Lab", "Kantin"],    # School areas
        ["Seragam", "Sepatu", "Dasi"],        # Uniform
        ["Ujian", "PR", "Tugas"]              # Activities
    ],

    # Body Parts (20+ human anatomy)
    "Tubuh": [
        ["Kepala", "Leher", "Bahu"],          # Upper body
        ["Tangan", "Lengan", "Jari"],         # Arms/hands
        ["Kaki", "Paha", "Betis"],            # Legs
        ["Mata", "Hidung", "Mulut"],          # Face
        ["Telinga", "Pipi", "Dagu"],          # Face parts
        ["Dada", "Perut", "Punggung"],        # Torso
        ["Rambut", "Kuku", "Kulit"]           # External features
    ]
}


_recent = deque(maxlen=20)
_lock = threading.Lock()


def pick_word() -> dict:
    """Pilih kelompok kata acak, hindari yang baru saja dipakai."""
    with _lock:
        pool = [
            (kategori, tuple(kelompok))
            for kategori, daftar in KATA.items()
            for kelompok in daftar
            if tuple(kelompok) not in _recent
        ]
        if not pool:
            _recent.clear()
            pool = [
                (kategori, tuple(kelompok))
                for kategori, daftar in KATA.items()
                for kelompok in daftar
            ]
        kategori, kelompok = random.choice(pool)
        _recent.append(kelompok)

    warga, spy = random.sample(kelompok, 2)
    return {
        "kategori": kategori,
        "warga": warga,
        "spy": spy,
        "kelompok": list(kelompok),
    }
