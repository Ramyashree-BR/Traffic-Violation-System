-- MySQL dump 10.13  Distrib 8.0.43, for Win64 (x86_64)
--
-- Host: localhost    Database: trafficdb
-- ------------------------------------------------------
-- Server version	8.0.43

/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;

--
-- Table structure for table `fines`
--

DROP TABLE IF EXISTS `fines`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `fines` (
  `FineID` int NOT NULL AUTO_INCREMENT,
  `ViolationID` int DEFAULT NULL,
  `PaymentStatus` enum('Pending','Completed') DEFAULT 'Pending',
  `PaymentMethod` varchar(50) DEFAULT NULL,
  `DatePaid` datetime DEFAULT NULL,
  `Amount` decimal(10,2) DEFAULT NULL,
  PRIMARY KEY (`FineID`),
  KEY `ViolationID` (`ViolationID`),
  CONSTRAINT `fines_ibfk_1` FOREIGN KEY (`ViolationID`) REFERENCES `violations` (`ViolationID`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=16 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `fines`
--

LOCK TABLES `fines` WRITE;
/*!40000 ALTER TABLE `fines` DISABLE KEYS */;
INSERT INTO `fines` VALUES (1,2,'Completed','Credit Card','2025-11-21 17:26:31',1000.00),(2,1,'Pending',NULL,NULL,500.00),(6,3,'Completed','Net Banking','2025-11-21 18:15:38',2000.00),(7,3,'Completed','Net Banking','2025-11-21 18:15:44',2000.00),(8,2,'Completed','Net Banking','2025-11-21 18:15:51',1000.00),(9,3,'Completed','Credit Card','2025-11-21 18:28:32',2000.00),(10,3,'Completed','Credit Card','2025-11-21 18:28:33',2000.00),(11,3,'Completed','Credit Card','2025-11-21 18:32:01',2000.00),(12,2,'Completed','Credit Card','2025-11-21 18:35:18',1000.00),(13,6,'Completed','Net Banking','2025-11-21 20:03:51',500.00),(14,6,'Completed','Net Banking','2025-11-21 20:04:01',500.00),(15,6,'Completed','Credit Card','2025-11-21 20:04:25',500.00);
/*!40000 ALTER TABLE `fines` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `loginuser`
--

DROP TABLE IF EXISTS `loginuser`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `loginuser` (
  `id` int NOT NULL AUTO_INCREMENT,
  `username` varchar(100) NOT NULL,
  `password` varchar(255) NOT NULL,
  `role` enum('admin','officer','user') NOT NULL DEFAULT 'user',
  PRIMARY KEY (`id`),
  UNIQUE KEY `username` (`username`)
) ENGINE=InnoDB AUTO_INCREMENT=4 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `loginuser`
--

LOCK TABLES `loginuser` WRITE;
/*!40000 ALTER TABLE `loginuser` DISABLE KEYS */;
INSERT INTO `loginuser` VALUES (1,'devAdmin','$2b$12$tzH8kPSKBJ2BgcwybKU7cetmzAdH./D7wRzlqnniF22e/pkciEIou','admin'),(2,'OfficerRoy','$2b$12$8B5LSGyk4mIS6JVdoAawiele9GzT5Pc5wUlS.CgmQvYIMiR19meGu','officer'),(3,'JohnDoe','$2b$12$EiQlyvabOJtL5w6VT5gdNOJlwH6U3yWnDWYq10sZzu1/xKPxhPItu','user');
/*!40000 ALTER TABLE `loginuser` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `users`
--

DROP TABLE IF EXISTS `users`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `users` (
  `UserID` int NOT NULL AUTO_INCREMENT,
  `Username` varchar(50) NOT NULL,
  `PasswordHash` varchar(255) NOT NULL,
  `Role` enum('admin','user') NOT NULL DEFAULT 'user',
  PRIMARY KEY (`UserID`),
  UNIQUE KEY `Username` (`Username`)
) ENGINE=InnoDB AUTO_INCREMENT=7 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `users`
--

LOCK TABLES `users` WRITE;
/*!40000 ALTER TABLE `users` DISABLE KEYS */;
INSERT INTO `users` VALUES (1,'ramya','$2b$12$.WyCZl2sDR6k4dDtgd..seRikTY/3INQoiLui0kdEvdTB5ssgOSdi','admin'),(2,'puneeth','$2b$12$0Qz/5MXtNMwLA.3wzCYKNuKB420KmbtMHZyxPnOVOmOLnKp4XiJwu','user'),(3,'arul','$2b$12$aQxaF1BFQCc546IojIcEhOVxibbHhUXN3p.kM/x/TYJNSL7guN3DC','admin'),(4,'venkat','venky123','admin'),(5,'LegacyAdmin','legacy_hash_123','admin'),(6,'LegacyUser','legacy_hash_456','user');
/*!40000 ALTER TABLE `users` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `vehicle`
--

DROP TABLE IF EXISTS `vehicle`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `vehicle` (
  `VehicleID` int NOT NULL AUTO_INCREMENT,
  `OwnerName` varchar(255) NOT NULL,
  `LicensePlate` varchar(50) NOT NULL,
  `VehicleType` varchar(50) DEFAULT NULL,
  `Contact` varchar(20) DEFAULT NULL,
  `Address` text,
  `RegisteredBy` varchar(80) DEFAULT NULL,
  PRIMARY KEY (`VehicleID`),
  UNIQUE KEY `LicensePlate` (`LicensePlate`)
) ENGINE=InnoDB AUTO_INCREMENT=12 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `vehicle`
--

LOCK TABLES `vehicle` WRITE;
/*!40000 ALTER TABLE `vehicle` DISABLE KEYS */;
INSERT INTO `vehicle` VALUES (1,'JohnDoe','TN05-AB-1234','Two Wheeler','9876543210','123 Main St, Chennai','devAdmin'),(2,'Alice Smith','KA01-XY-9876','Four Wheeler','9123456789','456 Cross Rd, Bangalore','OfficerRoy'),(3,'Robert Brown','MH12-PQ-5555','Truck','8887776665','789 Ind Estate, Mumbai','devAdmin'),(5,'UNKNOWN (1) (Auto-Detected)','TH25A0465','Motorcycle','N/A','N/A',NULL),(6,'UNKNOWN (2) (Auto-Detected)','KL09A03439','Motorcycle','N/A','N/A',NULL);
/*!40000 ALTER TABLE `vehicle` ENABLE KEYS */;
UNLOCK TABLES;

--
-- Table structure for table `violations`
--

DROP TABLE IF EXISTS `violations`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `violations` (
  `ViolationID` int NOT NULL AUTO_INCREMENT,
  `VehicleID` int DEFAULT NULL,
  `DateTime` datetime DEFAULT CURRENT_TIMESTAMP,
  `ViolationType` varchar(255) DEFAULT NULL,
  `FineAmount` decimal(10,2) DEFAULT NULL,
  `Status` enum('Unpaid','Paid') DEFAULT 'Unpaid',
  `Location` text,
  `ReportedBy` varchar(80) DEFAULT NULL,
  `evidence_image` varchar(255) DEFAULT NULL,
  PRIMARY KEY (`ViolationID`),
  KEY `VehicleID` (`VehicleID`),
  CONSTRAINT `violations_ibfk_1` FOREIGN KEY (`VehicleID`) REFERENCES `vehicle` (`VehicleID`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=10 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;

--
-- Dumping data for table `violations`
--

LOCK TABLES `violations` WRITE;
/*!40000 ALTER TABLE `violations` DISABLE KEYS */;
INSERT INTO `violations` VALUES (1,1,'2025-11-21 17:26:31','No Helmet',500.00,'Unpaid','Anna Salai Signal','OfficerRoy','evidence/img_001.jpg'),(2,2,'2025-11-21 17:26:31','Signal Jump',1000.00,'Paid','MG Road Junction','devAdmin','evidence/img_002.jpg'),(3,1,'2025-11-21 17:26:31','Overspeeding',2000.00,'Paid','ECR Road','OfficerRoy','evidence/img_003.jpg'),(6,5,'2025-11-21 19:40:10','Without Helmet',500.00,'Paid','Auto-Detected via Camera',NULL,'fb947653-7089-403c-93a7-b55e19c952df.png'),(7,5,'2025-11-21 20:05:51','Without Helmet',500.00,'Unpaid','Auto-Detected via Camera',NULL,'c26030f8-fc24-436c-8a9a-939276fef738.png'),(8,6,'2025-11-21 20:39:08','Without Helmet',500.00,'Unpaid','Auto-Detected via Camera',NULL,'a34344f6-a392-4d95-a711-8168a6aee18c.mp4'),(9,6,'2025-11-21 21:41:52','Without Helmet',500.00,'Unpaid','Auto-Detected via Camera',NULL,'ecd5a4df-6ee8-4ae6-ab9c-d993d9c77085.mp4');
/*!40000 ALTER TABLE `violations` ENABLE KEYS */;
UNLOCK TABLES;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

-- Dump completed on 2025-11-22  0:43:05
